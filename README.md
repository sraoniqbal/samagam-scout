# samagam-scout

Each day this reads the samagam dates from [samagams.org](https://samagams.org/), checks Google Flights fares through SerpApi, and saves both to `data/fares.json`.

- **Leaves from:** Seattle. For Canada: Vancouver or Abbotsford.
- **Flexible days:** up to 1 day before and 1 day after. India: 3 and 3. Australia: 2 to 3 days before, 1 after.
- **East and west coast on the same days:** only the west coast samagam is checked.
- **Best fare:** the lowest, or a nonstop that costs up to $75 more.
- **Left out:** flights that land after the samagam's first day.
- **Limit:** stays inside 250 free searches a month. Nearer trips are checked more often.

Fares are for 1 adult, round trip, in US dollars, as of the day shown. Check bag fees and the return time before you book.

The SerpApi key belongs in Settings > Secrets and variables > Actions, as `SERPAPI_KEY`. Never put it in a file here.
