"""The screens. Run it by double-clicking 'Open Finance Tracker.command'."""

import re
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import money
import store
from money import CURRENCIES, OWE, TYPES, format_amount, month_end, month_name

FIRST_MONTH = "2026-11"
TOTALS_IN = ["USD", "INR"]


# ---- helpers ----

def month_choices():
    """Every month from the first one up to today, newest first."""
    months = pd.period_range(FIRST_MONTH, max(FIRST_MONTH, str(date.today())[:7]), freq="M")
    return [str(m) for m in months][::-1]


def month_to_update():
    """This month once it is nearly over, otherwise last month."""
    choices = month_choices()
    nearly_over = month_end(choices[0]) - date.today() <= timedelta(days=6)
    return choices[0] if nearly_over or len(choices) == 1 else choices[1]


@st.cache_data(ttl=600, show_spinner="Looking up exchange rates...")
def look_up_rates(month, today):
    try:
        return money.fetch_rates(month, today)
    except Exception:  # offline, or the website is down or has changed
        return None


def rates_for(month):
    """{'USD': 1.0, ...} for a month, or None if we don't have them.

    Rates stop updating two days after the month ends, so old totals never shift."""
    saved = store.rates(month)
    if set(CURRENCIES) <= set(saved) and all(r["final"] for r in saved.values()):
        return {c: saved[c]["per_usd"] for c in CURRENCIES}
    found = look_up_rates(month, date.today())
    if found:
        per_usd, as_of = found
        store.save_rates(month, per_usd, as_of, date.today() >= month_end(month) + timedelta(days=2))
        return per_usd
    if set(CURRENCIES) <= set(saved):
        return {c: saved[c]["per_usd"] for c in CURRENCIES}
    return None


def chosen_currencies():
    """The currencies picked in Settings. All of them, until you change it."""
    saved = store.setting("currencies", ",".join(CURRENCIES)).split(",")
    return [c for c in CURRENCIES if c in saved] or CURRENCIES


def plain(text):
    """Stop characters like $ and * in a name from being treated as formatting."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!$|<>~:])", r"\\\1", text)


def linked_name(account):
    name = plain(account["name"])
    url = account["website"].replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    return f"[{name}]({url})" if url else name


def done(message):
    """Reload the page with fresh data and show a short message."""
    st.session_state.message = message
    st.rerun()


# ---- dashboard ----

def dashboard():
    months = store.saved_months()
    if not months:
        st.info("Nothing here yet. Add your accounts in the **Accounts** tab, "
                "then fill in your balances in **Month-end update**.")
        return

    month = st.selectbox("Month", months[::-1], format_func=month_name, key="dashboard_month")
    rows = store.balances(month)
    per_usd = rates_for(month)
    earlier = [m for m in months if m < month]
    last = earlier[-1] if earlier else None
    last_rows = store.balances(last) if last else []
    last_rates = rates_for(last) if last else None

    entered = {row["id"] for row in rows}
    missing = [a["name"] for a in store.accounts() if not a["closed"] and a["id"] not in entered]
    if missing:
        st.warning(f"No {month_name(month)} balance for: {plain(', '.join(missing))}. "
                   "The totals leave these out.")

    if per_usd:
        # More assets is good news (green) and more liabilities is bad news (red).
        for label, side, colors in [("Assets", "have", "normal"), ("Liabilities", "owe", "inverse")]:
            for box, currency in zip(st.columns(2), TOTALS_IN):
                now = money.total(rows, currency, per_usd, side)
                change = None
                if last_rates:
                    difference = now - money.total(last_rows, currency, last_rates, side)
                    change = f"{format_amount(difference, currency)} since {month_name(last)}"
                    if round(difference) == 0:
                        change = None
                box.metric(f"{label} in {currency}", format_amount(now, currency), change,
                           delta_color=colors, border=True)
    else:
        st.warning("Couldn't get exchange rates, so there are no totals. Check your internet "
                   "connection, or type the rates in under **Month-end update**.")

    history(months)

    if per_usd and last_rates:
        st.subheader("Why your net worth changed")
        table = []
        for currency in TOTALS_IN:
            moved, from_rates = money.explain_change(last_rows, rows, last_rates, per_usd, currency)
            table.append([f"In {currency}"] + [
                format_amount(x, currency).replace("$", r"\$") for x in (moved, from_rates, moved + from_rates)])
        st.table(pd.DataFrame(table, columns=["", "Money in or out", "Exchange rates", "Total change"])
                 .set_index(""))
        st.caption(f"Since {month_name(last)}. Net worth is assets minus liabilities. "
                   "Money in or out includes gains and losses on investments.")

    with st.expander(f"Every account in {month_name(month)}"):
        for row in rows:
            name, kind, amount = st.columns([3, 2, 2])
            name.markdown(linked_name(row))
            kind.caption(row["type"])
            sign = -1 if row["type"] == OWE else 1
            amount.markdown(plain(format_amount(sign * row["amount"], row["currency"], 2)))

    if per_usd:
        as_of = store.rates(month)["INR"]["as_of"]
        source = "typed in by you" if as_of == "manual" else f"from Frankfurter, {as_of}"
        st.caption(f"Rates {source}: 1 USD = {per_usd['INR']:.2f} INR, {per_usd['SGD']:.4f} SGD.")
    st.download_button("Download everything as CSV", pd.DataFrame(store.everything()).to_csv(index=False),
                       "finance-tracker.csv", "text/csv")


def history(months):
    if len(months) < 2:
        return
    st.subheader("Total assets over time")
    currency = st.segmented_control("Show in", TOTALS_IN, default="USD", key="history_currency") or "USD"
    points = []
    for month in months:
        per_usd = rates_for(month)
        if per_usd:
            value = money.total(store.balances(month), currency, per_usd, "have")
            points.append({"Month": pd.Timestamp(month + "-01"), "Assets": value,
                           "Label": format_amount(value, currency), "Name": month_name(month)})
    if not points:
        return
    chart = alt.Chart(pd.DataFrame(points)).mark_line(
        color="#2a78d6", strokeWidth=2, point=alt.OverlayMarkDef(size=70, color="#2a78d6")
    ).encode(
        x=alt.X("Month:T", title=None, axis=alt.Axis(format="%b %Y", tickCount="month", grid=False,
                                                    labelOverlap=True)),
        y=alt.Y("Assets:Q", title=f"Assets in {currency}", scale=alt.Scale(zero=False),
                axis=alt.Axis(format="~s", tickCount=5)),
        tooltip=[alt.Tooltip("Name:N", title="Month"), alt.Tooltip("Label:N", title="Assets")],
    ).properties(height=260)
    st.altair_chart(chart, width="stretch")


# ---- month-end update ----

def month_end_update():
    accounts = [a for a in store.accounts() if not a["closed"]]
    if not accounts:
        st.info("First, list your accounts in the **Accounts** tab.")
        return

    choices = month_choices()
    month = st.selectbox("Month", choices, index=choices.index(month_to_update()),
                         format_func=month_name, key="update_month")
    saved = {row["id"]: row["amount"] for row in store.balances(month)}
    earlier = [m for m in store.saved_months() if m < month]
    last = {row["id"]: row["amount"] for row in store.balances(earlier[-1])} if earlier else {}

    if saved:
        st.caption(f"{month_name(month)} is saved. Change anything and save again.")
    elif last:
        st.caption(f"Filled in with {month_name(earlier[-1])}'s amounts. Change what moved, then save.")
    else:
        st.caption("Click a name to open its website, then paste the balance here. Commas are fine.")

    typed = {}
    with st.form("balances", enter_to_submit=False):
        for account in accounts:
            i, currency = account["id"], account["currency"]
            name, box = st.columns([3, 2], vertical_alignment="center")
            details = f"{account['type']} · {currency}"
            if i in last:
                details += f" · last time {plain(format_amount(last[i], currency, 2))}"
            name.markdown(linked_name(account))
            name.caption(details)
            start = saved.get(i, last.get(i))
            typed[i] = box.text_input(
                f"{account['name']} ({currency})", "" if start is None else f"{start:,.2f}",
                key=f"amount_{month}_{i}", placeholder=f"Amount in {currency}", label_visibility="collapsed")
        submitted = st.form_submit_button(f"Save {month_name(month)}", type="primary")

    if submitted:
        amounts, problems = {}, []
        for account in accounts:
            text = typed[account["id"]]
            try:
                amount = money.parse_amount(text)
            except ValueError:
                problems.append(f"**{plain(account['name'])}**: couldn't read \"{plain(text)}\" as an amount.")
                continue
            if amount is not None and amount < 0 and account["type"] == OWE:
                problems.append(f"**{plain(account['name'])}**: type what you owe without a minus sign.")
            amounts[account["id"]] = amount
        if problems:
            st.error("Nothing was saved yet.\n\n" + "\n\n".join(problems))
        else:
            store.save_balances(month, amounts)
            blank = sum(a is None for a in amounts.values())
            done(f"{month_name(month)} saved." + (f" {blank} left blank." if blank else ""))

    exchange_rates(month)


def exchange_rates(month):
    with st.expander("Exchange rates"):
        current = rates_for(month) or {}
        manual = any(r["as_of"] == "manual" for r in store.rates(month).values())
        st.caption("Looked up automatically. Only type them in if that fails or you want a different rate.")
        with st.form("rates", border=False):
            boxes = st.columns(2)
            typed = {
                c: box.number_input(f"1 USD in {c}", min_value=0.0, value=current.get(c), format="%.4f",
                                    key=f"rate_{month}_{c}_{current.get(c)}")
                for c, box in zip(["INR", "SGD"], boxes)}
            if st.form_submit_button("Use these rates"):
                if all(typed.values()):
                    store.save_rates(month, {"USD": 1.0} | typed, "manual", True)
                    done("Rates saved.")
                else:
                    st.error("Fill in both rates.")
        if manual and st.button("Go back to automatic rates"):
            store.clear_rates(month)
            done("Back to automatic rates.")


# ---- accounts ----

def accounts_tab():
    accounts = store.accounts()
    st.subheader("Add an account")
    st.caption("One for each place your money is, and one for each person or bank you owe.")
    # The key changes after each save, which empties the form for the next account.
    count = st.session_state.setdefault("accounts_added", 0)
    with st.form(f"add_{count}"):
        details = account_boxes({}, f"add_{count}")
        if st.form_submit_button("Add account", type="primary"):
            details, problem = check_account(details, accounts)
            if problem:
                st.error(problem)
            else:
                store.add_account(details)
                st.session_state.accounts_added += 1
                done(f"{details['name']} added.")
    st.caption("Never put passwords or account numbers here. The app doesn't need them.")

    if accounts:
        st.subheader("Your accounts")
        st.caption("Click one to change it.")
    months_saved = store.months_saved_per_account()
    for account in accounts:
        edit_account(account, accounts, months_saved.get(account["id"], 0))


def account_boxes(account, key):
    """The four boxes that describe an account, used for both adding and editing."""
    left, right = st.columns(2)
    # An existing account keeps its currency even if that's no longer picked in Settings.
    currencies = [c for c in CURRENCIES if c in chosen_currencies() or c == account.get("currency")]
    return {
        "name": left.text_input("Name", account.get("name", ""), key=f"{key}_name",
                                placeholder="HDFC savings"),
        "website": right.text_input("Website (optional)", account.get("website", ""), key=f"{key}_website",
                                    placeholder="Where you see the balance"),
        "type": left.selectbox("Type", TYPES, key=f"{key}_type",
                               index=TYPES.index(account.get("type", TYPES[0]))),
        "currency": right.selectbox("Currency", currencies, key=f"{key}_currency_{'_'.join(currencies)}",
                                    index=currencies.index(account.get("currency", currencies[0]))),
    }


def check_account(details, others):
    """Tidy what was typed. Returns (tidied details, a problem to show or None)."""
    name, website = details["name"].strip(), details["website"].strip()
    if website and not re.match(r"(?i)https?://", website):
        website = "https://" + website
    details = details | {"name": name, "website": website}
    if not name:
        return details, "Give it a name first."
    if name.lower() in {a["name"].lower() for a in others}:
        return details, f"You already have an account called {plain(name)}."
    return details, None


def edit_account(account, accounts, months_saved):
    i = account["id"]
    label = f"{plain(account['name'])} · {account['type']} · {account['currency']}"
    with st.expander(label + (" · closed" if account["closed"] else "")):
        with st.form(f"edit_{i}", border=False):
            details = account_boxes(account, f"edit_{i}")
            closed = st.checkbox("Closed (hide it from future months but keep its history)",
                                 bool(account["closed"]), key=f"edit_{i}_closed")
            if st.form_submit_button("Save changes"):
                details, problem = check_account(details, [a for a in accounts if a["id"] != i])
                if details["currency"] != account["currency"] and months_saved > 1:
                    problem = (f"This has {months_saved} months saved in {account['currency']}. "
                               "Tick Closed and add a new account for the new currency.")
                if problem:
                    st.error(problem)
                else:
                    store.update_account(i, details | {"closed": int(closed)})
                    done(f"{details['name']} updated.")
        # Deleting an account with balances would change past totals, so only offer it before then.
        if not months_saved and st.button("Delete", key=f"delete_{i}"):
            store.delete_account(i)
            done(f"{account['name']} deleted.")


# ---- settings ----

def settings_tab():
    st.subheader("Currencies")
    picked = st.multiselect("Which currencies do you have accounts in?", CURRENCIES,
                            default=chosen_currencies(), key="currencies", on_change=save_currencies)
    if not picked:
        st.error("Pick at least one currency. Your last choice is still in use.")
    st.caption("Only these are offered when you add an account. Changes save by themselves.")

    unpicked = [a["name"] for a in store.accounts() if a["currency"] not in chosen_currencies()]
    if unpicked:
        st.info(f"You still have accounts in other currencies: {plain(', '.join(unpicked))}. "
                "They stay as they are and still count in your totals.")


def save_currencies():
    """Runs as soon as the choice changes, before the page is redrawn."""
    if st.session_state.currencies:
        store.save_setting("currencies", ",".join(st.session_state.currencies))


# ---- page ----

st.set_page_config(page_title="Finance Tracker", page_icon="💰")
st.title("Finance Tracker")
if "message" in st.session_state:
    st.toast(st.session_state.pop("message"), icon="✅")

names = ["Dashboard", "Month-end update", "Accounts", "Settings"]
if "first_tab" not in st.session_state:
    st.session_state.first_tab = names[0] if store.saved_months() else names[1] if store.accounts() else names[2]
for tab, screen in zip(st.tabs(names, default=st.session_state.first_tab),
                       [dashboard, month_end_update, accounts_tab, settings_tab]):
    with tab:
        screen()
