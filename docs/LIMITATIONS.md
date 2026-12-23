# Limits

**Data**
- Only the four sample sprints. There is no import from Jira or Azure DevOps.
- Working days are Monday to Friday. Public holidays and days off are not known.
- The projection counts items and extends the average pace. It is a warning sign, not a forecast. Items of different sizes count the same.
- Stand-up signals come from a few English phrases.

**AI**
- The critic checks facts it can compare: evidence, tickets, digits and listed words. It does not judge whether an explanation makes sense.
- Numbers written as words are not checked.
- The filter for instructions knows common English wording only.
- Two live runs on the same sprint can give different briefs.

**The app**
- The offline demo keeps decisions on the page only. Live runs are saved in a local SQLite file, in plain text.
- The API has no login and no rate limit.
- After a server restart, a paused run can still be decided, from the saved record.

**On purpose**
- No writing to Jira, Slack or GitHub.
- No measuring of individual people.
