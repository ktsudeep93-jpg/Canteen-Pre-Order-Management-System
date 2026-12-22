"""Streamlit interface for the Canteen Pre-Order Management System."""

from __future__ import annotations

from datetime import date, datetime
import pandas as pd
import streamlit as st

from database import (
    CATEGORIES,
    ORDER_STATUSES,
    add_menu_item,
    create_order,
    get_daily_summary,
    get_menu_items,
    get_order_details,
    get_order_export_rows,
    get_orders,
    initialize_database,
    set_item_availability,
    update_order_status,
)


initialize_database()

st.set_page_config(
    page_title="Canteen Pre-Order",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.7rem; padding-bottom: 3rem; }
      [data-testid="stSidebar"] { border-right: 1px solid #e8ecef; }
      .hero { padding: 1.35rem 1.5rem; border-radius: 16px;
              background: linear-gradient(115deg, #eaf8f0, #f7fbf8);
              border: 1px solid #dcefe3; margin-bottom: 1.15rem; }
      .hero h1 { margin: 0; color: #153e2b; font-size: 2rem; }
      .hero p { margin: .45rem 0 0; color: #4b6356; }
      div[data-testid="stMetric"] { border: 1px solid #e8ecef;
        padding: 1rem; border-radius: 12px; background: white; }
      .item-card { border: 1px solid #e8ecef; border-radius: 12px;
        padding: .8rem 1rem; margin-bottom: .5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def money(value: float) -> str:
    return f"₹{value:,.2f}"


def render_menu() -> None:
    st.subheader("Today’s menu")
    menu = get_menu_items(available_only=True)
    if not menu:
        st.info("There are no available items at the moment. Please check back soon.")
        return

    categories = sorted({item["category"] for item in menu})
    for category in categories:
        st.markdown(f"**{category}**")
        cols = st.columns(3)
        items = [item for item in menu if item["category"] == category]
        for index, item in enumerate(items):
            with cols[index % len(cols)]:
                st.markdown(
                    f'<div class="item-card"><strong>{item["item_name"]}</strong>'
                    f'<br><span style="color:#52645a">{money(item["price"])}</span></div>',
                    unsafe_allow_html=True,
                )


def place_order() -> None:
    st.subheader("Place a pre-order")
    available = get_menu_items(available_only=True)
    if not available:
        st.warning("No menu items are available for ordering right now.")
        return

    with st.form("place_order_form", clear_on_submit=True):
        left, right = st.columns(2)
        customer_name = left.text_input("Student name", placeholder="e.g. Asha Kumar")
        usn = right.text_input("USN", placeholder="e.g. 1AB23CS045")
        st.markdown("#### Select items")
        quantities: dict[int, int] = {}
        cols = st.columns(2)
        for index, item in enumerate(available):
            with cols[index % 2]:
                quantity = st.number_input(
                    f'{item["item_name"]} · {money(item["price"])}',
                    min_value=0,
                    max_value=20,
                    value=0,
                    step=1,
                    key=f'quantity_{item["item_id"]}',
                )
                quantities[item["item_id"]] = int(quantity)
        submitted = st.form_submit_button("Place order", type="primary", use_container_width=True)

    if submitted:
        try:
            order_id, total = create_order(customer_name, usn, quantities)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success(f"Order #{order_id} placed. Total: {money(total)}")
            st.balloons()


def manage_orders() -> None:
    st.subheader("Order queue")
    chosen_date = st.date_input("Order date", value=date.today(), key="orders_date")
    orders = get_orders(chosen_date.isoformat())
    if not orders:
        st.info("No orders found for this date.")
        return

    table_rows = [
        {
            "Order": f'#{order["order_id"]}',
            "Placed at": datetime.fromisoformat(order["order_date"]).strftime("%I:%M %p"),
            "Student": order["customer_name"],
            "USN": order["usn"],
            "Items": order["item_count"],
            "Total": money(order["total_amount"]),
            "Status": order["status"],
        }
        for order in orders
    ]
    st.dataframe(pd.DataFrame(table_rows), hide_index=True, use_container_width=True)
    export_rows = get_order_export_rows(chosen_date.isoformat())
    if export_rows:
        export_frame = pd.DataFrame(
            [
                {
                    "Order ID": row["order_id"],
                    "Placed at": row["order_date"],
                    "Student": row["customer_name"],
                    "USN": row["usn"],
                    "Status": row["status"],
                    "Item": row["item_name"],
                    "Quantity": row["quantity"],
                    "Item price": row["item_price"],
                    "Line total": row["line_total"],
                    "Order total": row["total_amount"],
                }
                for row in export_rows
            ]
        )
        st.download_button(
            "Download daily orders as CSV",
            data=export_frame.to_csv(index=False).encode("utf-8"),
            file_name=f"canteen-orders-{chosen_date.isoformat()}.csv",
            mime="text/csv",
        )

    st.markdown("#### Update order status")
    order_ids = [order["order_id"] for order in orders]
    selected_id = st.selectbox("Order", order_ids, format_func=lambda value: f"Order #{value}")
    selected = next(order for order in orders if order["order_id"] == selected_id)
    current_index = ORDER_STATUSES.index(selected["status"])
    with st.form("update_status_form"):
        new_status = st.selectbox("New status", ORDER_STATUSES, index=current_index)
        update = st.form_submit_button("Save status", type="primary")
    if update:
        update_order_status(selected_id, new_status)
        st.success(f"Order #{selected_id} is now {new_status.lower()}.")
        st.rerun()

    with st.expander(f"View items in order #{selected_id}"):
        detail = get_order_details(selected_id)
        if detail:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Item": row["item_name"],
                            "Quantity": row["quantity"],
                            "Price each": money(row["item_price"]),
                            "Subtotal": money(row["quantity"] * row["item_price"]),
                        }
                        for row in detail["items"]
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )


def menu_admin() -> None:
    st.subheader("Menu management")
    with st.expander("Add a menu item", expanded=False):
        with st.form("add_menu_item_form", clear_on_submit=True):
            name = st.text_input("Item name")
            category = st.selectbox("Category", CATEGORIES)
            price = st.number_input("Price (₹)", min_value=0.01, value=50.0, step=5.0)
            is_available = st.checkbox("Available to order", value=True)
            submitted = st.form_submit_button("Add item", type="primary")
        if submitted:
            try:
                add_menu_item(name, category, price, is_available)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.success(f"Added {name.strip()} to the menu.")
                st.rerun()

    items = get_menu_items()
    if not items:
        st.info("The menu is empty. Add the first item above.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "ID": item["item_id"],
                    "Item": item["item_name"],
                    "Category": item["category"],
                    "Price": money(item["price"]),
                    "Availability": "Available" if item["availability"] else "Paused",
                }
                for item in items
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )
    item_by_id = {item["item_id"]: item for item in items}
    selected_item = st.selectbox(
        "Change availability",
        list(item_by_id),
        format_func=lambda item_id: item_by_id[item_id]["item_name"],
    )
    currently_available = bool(item_by_id[selected_item]["availability"])
    action = "Pause ordering" if currently_available else "Make available"
    if st.button(action, key="toggle_availability"):
        set_item_availability(selected_item, not currently_available)
        st.success(f'{item_by_id[selected_item]["item_name"]} availability updated.')
        st.rerun()


def dashboard() -> None:
    st.subheader("Daily sales summary")
    chosen_date = st.date_input("Summary date", value=date.today(), key="summary_date")
    summary = get_daily_summary(chosen_date.isoformat())
    m1, m2, m3 = st.columns(3)
    m1.metric("Orders placed", summary["order_count"])
    m2.metric("Completed sales", money(summary["sales_total"]))
    m3.metric("Items ordered", summary["item_count"])

    st.markdown("#### Orders by status")
    if summary["status_counts"]:
        st.bar_chart(pd.Series(summary["status_counts"], name="Orders"))
    else:
        st.caption("No orders to summarize for this date.")


st.markdown(
    '<div class="hero"><h1>🥗 Canteen Pre-Order</h1>'
    '<p>Skip the queue. Pick your meal, place an order, and collect it when it’s ready.</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Campus Canteen")
    st.caption("Pre-order portal")
    page = st.radio(
        "Navigate",
        ["Order food", "Order dashboard", "Manage menu"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Order ahead and collect at the counter.")

if page == "Order food":
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        render_menu()
    with right:
        place_order()
elif page == "Order dashboard":
    dashboard()
    st.divider()
    manage_orders()
else:
    menu_admin()
