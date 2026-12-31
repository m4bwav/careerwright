# An offer has come

Load when the person has an offer, or expects one.

## Before anybody compares

- Thank them, ask for the offer in writing and for the date by which they need an answer. Set the date in the tracker: `track move <id> --stage offer --follow-up <that date>`.
- Tell the other companies in the process the same day that there is an offer and until when. They can hurry; they cannot guess.
- Run `cr.py offer offers.json` and send the list under "ask" back as one short set of questions. Vesting, the repayment of a signing bonus and the kind of stock change the result most.

## Reading the table

- Cash is what comes in any case. The bonus is a target: ask what was paid in the last two or three years. Stock is their number. For a company that is not listed, look at the offer with stock at zero first.
- Use `--years` for the time the person expects to stay. A grant that vests late or a signing bonus in two parts changes the order.
- Taxes and prices differ by place, and the table does not know them. For US metro areas the Bureau of Economic Analysis publishes regional price parities; look up the current ones.
- Repaying a signing bonus after leaving: ask for the clause. Some states limit it (California's rules changed again in 2026 and apply to contracts from 2027 on), so look the state up or use a law skill.
- What the table cannot weigh belongs beside it: the manager and team, what the person will learn, hours, how stable the company has to be for them, other employers nearby.

## Asking for more

- One amount, one reason, one message. "Could the salary be 168,000? That would match my other offer over four years" gives them something to say yes to; "is there room" does not. The note "would need N more salary" from `cr.py offer` is that amount. Never invent or inflate another offer.
- When salary is fixed by the level, ask for signing bonus, stock, start date or relocation in cash, or ask what it takes to be placed one level higher.
- Phone or email, whichever the person will really do. Ask once more at most, then decide.
- The risk is small and not zero. In a study of job seekers in US tech (Cullen and others 2025), about half of those with an offer negotiated and about half of those got more, on average 14% where it worked. About 2 in 100 of those asked about it had met a bad reaction, some of them a withdrawn offer. An offer that was only spoken is easier to take back. Say this to the person; do not promise that nothing can happen.

## Saying no, and hearing no

- Decline soon, with a reason nobody can argue with (the place, the kind of work, timing), and thank them by name.
- After a rejection: thank them, ask when to apply again and what to work on, and set that date: `track move <id> --stage rejected --follow-up <date>`. Many companies let people try again after 6 to 12 months (one author's word, not checked).
