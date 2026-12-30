CAMPUS PULSE – SYNTHETIC DATA README
=====================================

Purpose
-------
These files are synthetic practice data for the Campus Pulse Smart Canteen &
Student Experience Analytics project. They do not represent real students,
transactions, or a real college canteen.

Files
-----
1. sales.csv       : 152 rows including intentional data-quality issues.
2. feedback.csv    : 53 rows including intentional data-quality issues.
3. menu.json       : 15 menu master records.

Date range
----------
The valid sales and feedback records cover 2026-11-02 through 2026-11-13.

Currency
--------
All prices are in Indian Rupees (INR).

Sales columns
-------------
transaction_id    Unique sales line/transaction identifier.
order_date        Date in YYYY-MM-DD format (except intentionally invalid row).
order_time        Local canteen order time in HH:MM:SS format.
item              Menu item name.
category          Meals, Snacks, or Beverages.
quantity          Quantity sold on the sales line.
unit_price        Selling price per unit in INR.
sold_quantity     Quantity sold for the item/time-slot observation.
prepared_quantity Quantity prepared for the same item/date/time-slot observation.
time_slot         Breakfast, Lunch, or Evening.

Important grain and calculation note
------------------------------------
Each valid sales row represents one item observation for a particular date and
time slot. The prepared_quantity and sold_quantity values are at this same
item/date/time-slot grain. Do not sum prepared_quantity across duplicated
transaction rows. The intentional duplicate transaction row must be removed
before calculating unsold quantities.

For this dataset, quantity and sold_quantity are equal for valid rows.
Line revenue = quantity * unit_price.
Unsold quantity = prepared_quantity - sold_quantity, calculated only when both
quantities are valid and prepared_quantity >= sold_quantity.

Feedback columns
----------------
feedback_id   Unique feedback identifier.
order_date    Date of feedback in YYYY-MM-DD format.
item          Menu item being rated.
rating        Synthetic rating on a 1–5 scale.
wait_minutes  Waiting time in minutes; must be non-negative.
comment       Synthetic feedback text.

Intentional data-quality issues
-------------------------------
sales.csv:
- Duplicate transaction_id (TXN0001).
- Blank item name.
- Negative quantity.
- Invalid date.
- Negative unit price.
- Sold quantity greater than prepared quantity.
- Invalid time_slot value.
- Missing unit_price.

feedback.csv:
- Duplicate feedback_id (FB001).
- Rating outside 1–5.
- Negative wait_minutes.
- Invalid date.
- Blank item name.

Suggested validation policy
---------------------------
- IDs must be present and unique.
- Item names must match the menu master after trimming whitespace.
- Categories and time slots must belong to the documented allowed values.
- Dates must parse successfully.
- Quantity, sold_quantity, prepared_quantity and unit_price must be non-negative.
- Rating must be an integer from 1 to 5.
- wait_minutes must be non-negative.
- Reject invalid records with a reason; do not silently delete them.

Dataset generation
------------------
Generated deterministically with a fixed random seed for repeatable practice.
