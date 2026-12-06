# Illinois Community College Contract Finder

Search one or more of Illinois's 39 community college districts (48 colleges) and get, for each:

- **Its posted union contracts**: full-time faculty, adjunct faculty, professional-technical staff, support staff, custodial and police. Each one shows its years, its union, and whether it is current, expiring this year, or expired. A president's contract is also listed when the college posts it.
- **Faculty**: full-time and part-time (adjunct) instructional staff and the percent who teach part time. Also students per faculty member and full-time-equivalent students per full-time faculty member.
- **Pay**: average full-time faculty salary, overall and by rank.
- **Money**:
  - in-district tuition and fees
  - spending on instruction per student
  - the share of spending on instruction, and the share on salaries and benefits
  - state funding, property-tax funding and tuition revenue
  - net position (reserves).
- Links to each college's **College Navigator** page and website.

The site also has the same tools as the K-12 Contract Finder:

- **Compare side by side**, with the Illinois median for each measure.
- **Add comparable colleges**, which adds the closest in size.
- **Search contract language** across the chosen colleges' contracts.
- A **feed of new and updated contracts**.
- **Shareable links**.

Created by Kyle Stern, President of West Suburban Teachers Union, Local 571.

## How it stays up to date

| What | Source | When |
|---|---|---|
| Union contracts (new, changed, taken down) | Each college district's website | Every Sunday night |
| Faculty, salaries, enrollment, tuition, finances | U.S. Dept. of Education IPEDS, via the Urban Institute Education Data API, plus NCES's Employees by Assigned Position file for part-time faculty | Checked every Sunday. A new year flows in when it's published, usually once a year. |

City Colleges of Chicago (7 colleges) and Illinois Eastern Community Colleges (4 colleges) appear as one district each, because each district bargains as one unit. The figures for each college are shown under "Each of the colleges." IPEDS reports Illinois Eastern's money and enrollment together under Olney Central College.

**About the law:** Illinois requires K-12 school districts to post their union contracts (105 ILCS 5/10-20.44). The Public Community College Act does not say the same for community colleges. Many colleges post their contracts anyway. Any contract can be requested under the Freedom of Information Act (5 ILCS 140).

## Fixing what the automatic search misses

- **Add a contract link by hand** in `data/contracts_manual.csv`, one line per contract. Hand-added links are re-checked every week, and their text can be searched.
- **Fix a college's website address** in `data/websites.json`.
- **Members can report problems** using the site's "report a problem" links, which open a form on the repository's Issues tab.

**To re-check some colleges right away:**
1. Go to Actions → Update data and publish → Run workflow.
2. Under *What to refresh*, enter `contracts`.
3. List the district numbers (for example `524,508`).

## Files

- `index.html` is the website.
- `data/` holds everything the site shows; the weekly run rewrites these files.
- `scripts/update.py` runs the refresh.
- `scripts/ipeds.py` gets the federal figures.
- `scripts/contracts.py` finds the contracts.
- `tests/test_offline.py` holds offline checks.
- `.github/workflows/update.yml` sets the schedule.
