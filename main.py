import argparse
from datetime import datetime, date

# Assuming SessionLocal is defined in app.crud and can be imported
# and CRUD functions are in app.crud
from app.crud import (
    SessionLocal,
    add_item, get_all_items, get_item_by_id, update_item_details, delete_item,
    lend_item, return_item, get_lent_items, get_overdue_items, get_all_lending_records,
    get_lending_record_by_id, consume_item # Added consume_item
)
# Models for type hinting or direct use if needed (e.g. printing details)
from database.schema import Item, LendingRecord, Base, engine

# Ensure tables are created (idempotent call)
Base.metadata.create_all(bind=engine)

# --- Handler Functions ---

def handle_add_item(args):
    with SessionLocal() as db:
        try:
            reorder_level = int(args.reorder_lvl) if args.reorder_lvl is not None else None
            consumption_rate = int(args.consume_rate) if args.consume_rate is not None else None
            quantity = int(args.qty) if args.qty is not None else 1

            item = add_item(db, # Pass the session
                name=args.name,
                description=args.desc,
                quantity=quantity,
                category=args.cat,
                is_consumable=args.consumable,
                reorder_level=reorder_level,
                consumption_rate=consumption_rate
            )
            # TODO comments regarding session management in crud.py's add_item are now resolved.

            if item:
                print(f"Item '{item.name}' added with ID {item.id}.")
                if args.consumable:
                    print(f"  Type: Consumable, Reorder Level: {item.reorder_level}, Consumption Rate: {item.consumption_rate} units/period")
            else:
                # This case might not be hit if add_item raises an exception on failure
                print("Failed to add item. The item might already exist or there was a database error.")
        except Exception as e:
            print(f"Error adding item: {e}")

def handle_list_items(args):
    with SessionLocal() as db:
        items = get_all_items(db) # Pass the session
        if not items:
            print("No items found in the inventory.")
        return
    print("\n--- Inventory Items ---")
    for item in items:
        consumable_details = ""
        if item.is_consumable:
            consumable_details = f" (Consumable, RL: {item.reorder_level or 'N/A'}, CR: {item.consumption_rate or 'N/A'})"
        print(f"ID: {item.id:<3} | Name: {item.name:<20} | Qty: {item.quantity:<5} | Category: {item.category or 'N/A':<15}{consumable_details}")
        if item.description:
            print(f"  Desc: {item.description}")
    print("--- End of List ---")

def handle_view_item(args):
    with SessionLocal() as db:
        item = get_item_by_id(db, item_id=args.item_id) # Pass the session
        if item:
            print("\n--- Item Details ---")
            print(f"ID: {item.id}")
            print(f"Name: {item.name}")
            print(f"Description: {item.description or 'N/A'}")
            print(f"Quantity: {item.quantity}")
            print(f"Category: {item.category or 'N/A'}")
            print(f"Is Consumable: {'Yes' if item.is_consumable else 'No'}")
            if item.is_consumable:
                print(f"Reorder Level: {item.reorder_level or 'N/A'}")
                print(f"Consumption Rate: {item.consumption_rate or 'N/A'} units/period")
            print("--- End of Details ---")
        else:
            print(f"Item with ID {args.item_id} not found.")

def handle_update_item(args):
    with SessionLocal() as db:
        update_payload = {}
        # Populate payload with provided arguments, skipping None values
        # and using the correct argparse dest names
        if args.name is not None:
            update_payload['name'] = args.name
        if args.desc is not None:
            update_payload['description'] = args.desc
        if args.qty is not None:
            update_payload['quantity'] = args.qty
        if args.cat is not None:
            update_payload['category'] = args.cat

        if args.make_consumable: # from mutually exclusive group
            update_payload['is_consumable'] = True
        elif args.make_non_consumable: # from mutually exclusive group
            update_payload['is_consumable'] = False

        # These are direct from argparse, so use args.reorder_lvl and args.consume_rate
        if args.reorder_lvl is not None:
            update_payload['reorder_level'] = args.reorder_lvl
        if args.consume_rate is not None:
            update_payload['consumption_rate'] = args.consume_rate

        if not update_payload:
            print("No update parameters provided. Use --name, --qty, --make-consumable, etc.")
            return

        item = update_item_details(db, item_id=args.item_id, **update_payload)
        if item:
            print(f"Item ID {args.item_id} updated successfully.")
        else:
            print(f"Item with ID {args.item_id} not found or update failed.")

def handle_delete_item(args):
    with SessionLocal() as db:
        if delete_item(db, item_id=args.item_id): # Pass the session
            print(f"Item ID {args.item_id} deleted successfully.")
        else:
            # delete_item in crud.py now returns False on general error too, not just not found
            print(f"Failed to delete item ID {args.item_id}.")

def handle_consume_item(args):
    with SessionLocal() as db:
        # We need the item's state BEFORE consumption to provide better feedback
        # because consume_item from crud returns the item *after* potential changes,
        # or the original item if a check fails (e.g. not consumable, not enough qty)
        item_before_consumption = get_item_by_id(db, args.item_id)

        if not item_before_consumption:
            print(f"Error: Item with ID {args.item_id} not found.")
            return

        original_quantity = item_before_consumption.quantity
        is_originally_consumable = item_before_consumption.is_consumable

        # Call consume_item ONCE
        processed_item = consume_item(db, args.item_id, args.quantity)

        if processed_item is None: # Should only happen if item deleted between get_item_by_id and consume_item
            print(f"Error processing consumption for item ID {args.item_id}. Item may have vanished or other DB error.")
            return

        # Now use processed_item and original_quantity/is_originally_consumable for feedback
        if not is_originally_consumable: # Check based on original state (item was not consumable)
            # crud.consume_item would have returned the item unchanged.
            print(f"Error: Item '{processed_item.name}' (ID: {processed_item.id}) is not consumable.")
        elif processed_item.quantity < original_quantity: # Successful consumption
            print(f"Consumed {args.quantity} of item '{processed_item.name}' (ID: {processed_item.id}). New quantity: {processed_item.quantity}.")
        elif processed_item.quantity == original_quantity : # No change in quantity for a consumable item
            if args.quantity <=0 : # Attempted to consume zero or negative
                 print(f"Quantity to consume must be positive. Requested: {args.quantity}.")
            else: # Must be "not enough quantity"
                 print(f"Error: Not enough quantity of '{processed_item.name}' (ID: {processed_item.id}) to consume {args.quantity}. Available: {original_quantity}.")
        else: # Should not happen if quantity increased or other strange event
            print(f"Could not consume item ID {args.item_id}. Requested: {args.quantity}, Original Qty: {original_quantity}, New Qty: {processed_item.quantity}.")


# --- Lending Handler Functions ---

def parse_date(date_string: str) -> date | None:
    if not date_string:
        return None
    try:
        return datetime.strptime(date_string, '%Y-%m-%d').date()
    except ValueError:
        print(f"Error: Date format must be YYYY-MM-DD. Received: {date_string}")
        return None

def handle_lend_item(args):
    due_d = parse_date(args.due_date)
    if not due_d:
        return

    with SessionLocal() as db:
        # Check if item exists and is available (basic check)
        # get_item_by_id now requires the session 'db' as its first argument
        item_to_lend = get_item_by_id(db, args.item_id)
        if not item_to_lend:
            print(f"Error: Item with ID {args.item_id} not found.")
            return
        if item_to_lend.quantity < 1:
            print(f"Error: Item '{item_to_lend.name}' (ID: {args.item_id}) is out of stock.")
            return

        # lend_item in crud.py requires a session
        record = lend_item(db, item_id=args.item_id, borrower_name=args.borrower, due_date=due_d)
        if record:
            # Optional: Decrement item quantity (if not handled by lend_item itself)
            # For now, assume lend_item does not modify item quantity, so we do it here.
            # This should ideally be transactional with lend_item.
            item_to_lend_for_update = db.query(Item).filter(Item.id == args.item_id).first()
            if item_to_lend_for_update:
                 item_to_lend_for_update.quantity -= 1
                 db.commit()
            print(f"Item ID {args.item_id} ('{item_to_lend.name}') lent to '{args.borrower}'. Record ID: {record.id}. Due: {record.due_date}.")
        else:
            print(f"Failed to lend item ID {args.item_id}.")


def handle_return_item(args):
    return_d = parse_date(args.return_date) if args.return_date else date.today()
    if not return_d: # parse_date would have printed error if format was wrong
        if args.return_date: # Only if a date was provided and it was invalid
            return
        # If no date provided, return_d is already date.today()

    with SessionLocal() as db:
        # return_item in crud.py requires a session
        record = return_item(db, lending_record_id=args.lending_record_id, returned_date=return_d)
        if record:
            # Optional: Increment item quantity
            item_to_update_qty = db.query(Item).filter(Item.id == record.item_id).first()
            if item_to_update_qty:
                item_to_update_qty.quantity += 1
                db.commit()
            print(f"Lending Record ID {args.lending_record_id} marked as returned on {record.returned_date}.")
        else:
            print(f"Lending Record ID {args.lending_record_id} not found or already returned.")

def handle_list_lent_items(args):
    with SessionLocal() as db:
        # get_lent_items in crud.py requires a session
        records = get_lent_items(db)
        if not records:
            print("No items are currently lent out.")
            return
        print("\n--- Currently Lent Items ---")
        for record in records:
            item_name = "N/A"
            # Fetch item details for better display (could be joined in the query too)
            item_name_result = db.query(Item.name).filter(Item.id == record.item_id).scalar()
            if item_name_result:
                item_name = item_name_result
            print(f"Record ID: {record.id:<4} | Item ID: {record.item_id:<4} (Name: {item_name:<20}) | Borrower: {record.borrower_name:<15} | Lent: {record.lent_date} | Due: {record.due_date}")
        print("--- End of List ---")

def handle_list_overdue_items(args):
    with SessionLocal() as db:
        # get_overdue_items in crud.py requires a session
        records = get_overdue_items(db)
        if not records:
            print("No items are currently overdue.")
            return
        print("\n--- Overdue Items ---")
        for record in records:
            item_name = "N/A"
            item_name_result = db.query(Item.name).filter(Item.id == record.item_id).scalar()
            if item_name_result:
                item_name = item_name_result
            print(f"Record ID: {record.id:<4} | Item ID: {record.item_id:<4} (Name: {item_name:<20}) | Borrower: {record.borrower_name:<15} | Lent: {record.lent_date} | Due: {record.due_date}")
        print("--- End of List ---")


def main():
    parser = argparse.ArgumentParser(description="Inventory Management CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands", required=True)

    # --- Item Management ---
    item_parser = subparsers.add_parser("item", help="Manage inventory items")
    item_subparsers = item_parser.add_subparsers(dest="item_command", help="Item operations", required=True)

    # item add
    add_item_p = item_subparsers.add_parser("add", help="Add a new item")
    add_item_p.add_argument("--name", required=True, help="Name of the item")
    add_item_p.add_argument("--desc", help="Description of the item")
    add_item_p.add_argument("--qty", type=int, default=1, help="Quantity of the item (default: 1)")
    add_item_p.add_argument("--cat", help="Category of the item")
    add_item_p.add_argument("--is_consumable", action="store_true", dest="consumable", help="Mark item as consumable") # Explicit dest
    add_item_p.add_argument("--reorder_lvl", type=int, help="Reorder level for consumable item")
    add_item_p.add_argument("--consume_rate", type=int, help="Consumption rate for consumable item (units per period)")
    add_item_p.set_defaults(func=handle_add_item)

    # item list
    list_items_p = item_subparsers.add_parser("list", help="List all items")
    list_items_p.set_defaults(func=handle_list_items)

    # item view
    view_item_p = item_subparsers.add_parser("view", help="View a specific item's details")
    view_item_p.add_argument("item_id", type=int, help="ID of the item to view")
    view_item_p.set_defaults(func=handle_view_item)

    # item update
    update_item_p = item_subparsers.add_parser("update", help="Update an existing item")
    update_item_p.add_argument("item_id", type=int, help="ID of the item to update")
    update_item_p.add_argument("--name", help="New name for the item")
    update_item_p.add_argument("--desc", help="New description")
    update_item_p.add_argument("--qty", type=int, help="New quantity")
    update_item_p.add_argument("--cat", help="New category")

    consumable_group = update_item_p.add_mutually_exclusive_group()
    consumable_group.add_argument("--make-consumable", action="store_true", help="Set item as consumable")
    consumable_group.add_argument("--make-non-consumable", action="store_true", help="Set item as non-consumable")

    update_item_p.add_argument("--reorder_lvl", type=int, help="New reorder level (for consumables)")
    update_item_p.add_argument("--consume_rate", type=int, help="New consumption rate (for consumables)")
    update_item_p.set_defaults(func=handle_update_item)

    # item delete
    delete_item_p = item_subparsers.add_parser("delete", help="Delete an item")
    delete_item_p.add_argument("item_id", type=int, help="ID of the item to delete")
    delete_item_p.set_defaults(func=handle_delete_item)

    # item consume
    consume_item_p = item_subparsers.add_parser("consume", help="Consume a quantity of an item")
    consume_item_p.add_argument("item_id", type=int, help="ID of the item to consume")
    consume_item_p.add_argument("--quantity", type=int, default=1, help="Quantity to consume (default: 1)")
    consume_item_p.set_defaults(func=handle_consume_item)

    # --- Lending Management (using 'loan' as sub-command to avoid 'lend lend') ---
    loan_parser = subparsers.add_parser("loan", help="Manage item lending and returns")
    loan_subparsers = loan_parser.add_subparsers(dest="loan_command", help="Lending operations", required=True)

    # loan lend
    lend_item_p = loan_subparsers.add_parser("lend", help="Lend an item to a borrower")
    lend_item_p.add_argument("item_id", type=int, help="ID of the item to lend")
    lend_item_p.add_argument("--borrower", required=True, help="Name of the borrower")
    lend_item_p.add_argument("--due_date", required=True, help="Due date in YYYY-MM-DD format")
    lend_item_p.set_defaults(func=handle_lend_item)

    # loan return
    return_item_p = loan_subparsers.add_parser("return", help="Mark an item as returned")
    return_item_p.add_argument("lending_record_id", type=int, help="ID of the lending record")
    return_item_p.add_argument("--return_date", help="Return date in YYYY-MM-DD format (default: today)")
    return_item_p.set_defaults(func=handle_return_item)

    # loan list_lent (renamed from 'list' to be more specific)
    list_lent_p = loan_subparsers.add_parser("list_lent", help="List all currently lent items")
    list_lent_p.set_defaults(func=handle_list_lent_items)

    # loan list_overdue (renamed from 'list_overdue' for consistency, or just 'overdue')
    list_overdue_p = loan_subparsers.add_parser("overdue", help="List all overdue items")
    list_overdue_p.set_defaults(func=handle_list_overdue_items)

    args = parser.parse_args()

    # Ensure DB is created before any command
    # Base.metadata.create_all(bind=engine) # Moved to top for early creation

    if hasattr(args, 'func'):
        args.func(args)
    else:
        # This typically happens if a subparser is defined but no actual command is called
        # e.g., 'python main.py item' without add/list etc.
        # Or if 'dest' is missing in add_subparsers, or 'required=True' is missing.
        if args.command == "item":
             item_parser.print_help()
        elif args.command == "loan":
             loan_parser.print_help()
        else:
             parser.print_help()

if __name__ == "__main__":
    main()
