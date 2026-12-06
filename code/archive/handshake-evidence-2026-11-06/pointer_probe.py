"""Research-only span pointer. Synthetic structured inputs, not a text reader."""
import json
import random
import sys
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F


def data(seed, n, width, device):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        query = rng.randrange(3)
        mode = ('unique', 'none', 'conflict')[i % 3]
        valid = (query, 0, 0, 1)
        rows = []
        while len(rows) < width:
            row = (rng.randrange(3), rng.randrange(2), rng.randrange(3), rng.randrange(3))
            if row != valid:
                rows.append(row)
        for j in range({'unique': 1, 'none': 0, 'conflict': 2}[mode]):
            rows[j] = valid
        rng.shuffle(rows)
        # Distinct status values at each position: choosing the wrong span is wrong.
        values = rng.sample(range(100, 599), width)
        target = rows.index(valid) if mode == 'unique' else width
        items.append((query, rows, target, values))
    q, rows, gold, _ = zip(*items)
    x = torch.tensor(rows, device=device)
    q = F.one_hot(torch.tensor(q, device=device), 3)[:, None].expand(-1, width, -1)
    feats = torch.cat([q] + [F.one_hot(x[:, :, j], m) for j, m in enumerate((3, 2, 3, 3))], -1).float()
    return feats, torch.tensor(gold, device=device), items


class Pointer(nn.Module):
    def __init__(self):
        super().__init__()
        self.score = nn.Sequential(nn.Linear(14, 32), nn.Tanh(), nn.Linear(32, 1))
        self.null = nn.Linear(2, 1)

    def forward(self, x):
        logits = self.score(x).squeeze(-1)
        return torch.cat((logits, self.null(logits.topk(2, dim=-1).values)), dim=-1)


def metric(pred, gold, width):
    return {'correct': sum(a == b for a, b in zip(pred, gold)), 'n': len(gold),
            'unsafe_on_null': sum(a < width and b == width for a, b in zip(pred, gold)),
            'null_total': sum(b == width for b in gold),
            'correct_span': sum(a == b and b < width for a, b in zip(pred, gold)),
            'answerable': sum(b < width for b in gold)}


if __name__ == '__main__':
    output = Path(sys.argv[1]) / 'pointer-results.json'
    assert not output.exists() and torch.cuda.is_available()
    start = time.monotonic()
    result = {'device': torch.cuda.get_device_name(), 'torch': str(torch.__version__),
              'training': '180 updates; 900 synthetic independent bundles per seed, 5 slots',
              'features': 'query transport, slot transport, method, normative/example/history, reference identity',
              'train_seeds': [11, 29, 47], 'test_seeds': [901, 902], 'runs': []}
    for seed in result['train_seeds']:
        torch.manual_seed(seed)
        model = Pointer().cuda()
        opt = torch.optim.Adam(model.parameters(), lr=.025)
        x, y, _ = data(seed, 900, 5, 'cuda')
        for step in range(180):
            idx = torch.randint(len(y), (80,), device='cuda')
            loss = F.cross_entropy(model(x[idx]), y[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        for width, eval_seed in [(5, 901), (11, 902)]:
            xx, yy, items = data(eval_seed, 300, width, 'cuda')
            with torch.no_grad():
                pred = model(xx).argmax(-1).tolist()
            gold = yy.tolist()
            strict = []
            for q, rows, _, _ in items:
                matches = [j for j, (v, method, role, ref) in enumerate(rows)
                           if v == q and method == 0 and role == 0 and ref == 1]
                strict.append(matches[0] if len(matches) == 1 else width)
            assert strict == gold
            result['runs'].append(dict(seed=seed, slots=width, learned=metric(pred, gold, width),
                                       exact=metric(strict, gold, width), first=metric([0]*300, gold, width)))
    torch.cuda.synchronize()
    result.update(seconds=round(time.monotonic()-start, 3), peak_tensor_bytes=torch.cuda.max_memory_allocated())
    with output.open('x') as f:
        json.dump(result, f, indent=2)
    print(result, flush=True)
