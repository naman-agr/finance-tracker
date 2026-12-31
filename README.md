# finance-tracker
A simple app to track my money across currencies.


## Using it

Double-click **Open Finance Tracker.command**. It opens in your browser. The first time takes a minute or two while it installs what it needs. To quit, close the Terminal window that came with it.

1. **Accounts:** add each place your money is, and each person or bank you owe.
2. **Month-end update:** click each name to open its website, paste the balance, and save.
3. **Dashboard:** your assets and liabilities in USD and INR, and your total assets over time.

## Where things are

- `app.py`: the screens
- `money.py`: the arithmetic and exchange rates (from [Frankfurter](https://frankfurter.dev))
- `store.py`: saving and loading

Your balances are **not** in this repo. They live in `FinanceTrackerData` in your home folder, with a backup from each day you make changes.
