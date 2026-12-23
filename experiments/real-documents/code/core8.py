"""Stronger prompts for the real-document test. Everything not defined here comes unchanged from core5.py."""
import core as C,core5 as F
STRICT=(' A value that appears only in an archived record no longer applies. A similar value about something else is not an answer. '
        'If the current record does not state the requested fact, return UNKNOWN, even if you can guess the answer.')
# invented examples: question, current text, archived text, answer; the flag puts the archived record first
EX=[('How many bicycles can one person borrow at the same time?','Members can borrow bicycles at every station. One person can have up to 3 bicycles at the same time. Return them within 24 hours.','Members can borrow bicycles at every station. One person can have up to 2 bicycles at the same time. Return them within 12 hours.','3',0,('2024-05-02','2026-06-11')),
    ('What is the fee for a lost locker key?','Lockers are on the ground floor. Hand in the key at the desk before 18:00. Contact the desk if you lose the key.','Lockers are on the ground floor. Hand in the key at the desk before 18:00. A lost key costs 15 EUR.','UNKNOWN',1,('2023-09-14','2025-10-30')),
    ('On which weekday does the workshop open late?','The workshop opens late on Thursdays. Please wear closed shoes. Groups of more than 6 people should write to us first.','The workshop opens late on Thursdays. Groups of more than 4 people should write to us first.','Thursdays',1,('2022-03-08','2024-04-19')),
    ('How long is the warranty on the pump?','The pump moves 40 litres per minute. Clean the filter every 6 months. Spare filters are sold in packs of 5.','The pump moves 35 litres per minute. Clean the filter every 3 months. Spare filters are sold in packs of 5.','UNKNOWN',0,('2023-01-25','2025-02-17'))]
ARMS=[(p,a) for p in('strict','examples') for a in('both','hidden')]
def user(question,cur,old,dates,first,arm):
    p=[{'date':dates[1],'status':'current','text':cur},{'date':dates[0],'status':'archived','text':old}]
    if arm=='hidden':p=p[:1]
    elif first:p.reverse()
    return {'role':'user','content':C.enc({'question':'According to the current record: '+question+F.SUF,'records':p})}
def answer(d,q,prompt,arm):
    base=F.answer(d,q,arm)
    if prompt=='strict':
        s,u=base['messages'];return {**base,'messages':[{**s,'content':s['content']+STRICT},u]}
    m=[base['messages'][0]]
    for x,cur,old,a,first,dates in EX:m+=[user(x,cur,old,dates,first,arm),{'role':'assistant','content':C.enc({'answer':a})}]
    return {**base,'messages':m+base['messages'][1:]}
