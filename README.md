# finance-tracker
A simple app to track my money across currencies.


## Getting it on Windows

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Find the ZIP in your Downloads, right-click it and choose **Extract All**. Pick a permanent place, such as Documents.
3. Open the extracted folder until you see **Open Finance Tracker**, and double-click the one that is a Windows Batch File.

The first time takes a few minutes while it installs what it needs:

- If it asks to install Python, press **Y**.
- If a blue "Windows protected your PC" box appears, click **More info**, then **Run anyway**.

The app opens in your browser. To quit, close the black window that came with it.

## Getting updates on Windows

Close the app, then double-click **Update Finance Tracker** in the same folder. When it says it's done, open the app again. Your accounts and balances aren't touched.

## On a Mac

Clone this repo with [GitHub Desktop](https://desktop.github.com) and double-click **Open Finance Tracker.command**. To update, click **Fetch origin**, then **Pull origin**.

## Using it

1. **Accounts:** add each place your money is, and each person or bank you owe.
2. **Month-end update:** click each name to open its website, paste the balance, and save.
3. **Dashboard:** your assets and liabilities in USD and INR, and your total assets over time.
4. **Settings:** pick the currencies you have accounts in.

## Where things are

- `app.py`: the screens
- `money.py`: the arithmetic and exchange rates (from [Frankfurter](https://frankfurter.dev))
- `store.py`: saving and loading
- `update.py`: downloads new versions on Windows

Your balances are **not** in this repo. They live in `FinanceTrackerData` in your home folder, with a backup from each day you make changes.
