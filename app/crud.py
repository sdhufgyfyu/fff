from sqlalchemy.orm import sessionmaker, Session
from database.schema import Item, LendingRecord, engine  # Assuming Item, LendingRecord and engine are in database.schema
from datetime import date, timedelta

# Create a SessionLocal class to generate database sessions
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def add_item(db: Session, name: str, description: str = None, quantity: int = 1, category: str = None,
             is_consumable: bool = False, reorder_level: int = None, consumption_rate: int = None) -> Item:
    """
    Creates a new Item object, adds it to the session, commits to the database, and returns the created Item object.
    """
    new_item = Item(
        name=name,
        description=description,
        quantity=quantity,
        category=category,
        is_consumable=is_consumable,
        reorder_level=reorder_level,
        consumption_rate=consumption_rate
    )
    try:
        db.add(new_item)
        db.commit()
        db.refresh(new_item)
        return new_item
    except Exception as e:
        db.rollback()
        raise e
    # finally: # Session is managed by the caller
        # db.close()

def get_item_by_id(db: Session, item_id: int) -> Item | None:
    """
    Queries the database for an Item with the given item_id.
    Returns the Item object if found, otherwise None.
    """
    # try: # Try-finally not strictly needed if caller manages session errors
    item = db.query(Item).filter(Item.id == item_id).first()
    return item
    # finally:
        # db.close()

def get_all_items(db: Session) -> list[Item]:
    """
    Queries the database for all Item objects.
    Returns a list of Item objects.
    """
    # try:
    items = db.query(Item).all()
    return items
    # finally:
        # db.close()

def update_item_details(db: Session, item_id: int, name: str = None, description: str = None, quantity: int = None,
                        category: str = None, is_consumable: bool = None, reorder_level: int = None,
                        consumption_rate: int = None) -> Item | None:
    """
    Retrieves the item by item_id. If found, updates its attributes with any provided values (if not None).
    Commits the changes to the database. Returns the updated Item object, or None if the item was not found.
    """
    try:
        item = db.query(Item).filter(Item.id == item_id).first()
        if item:
            if name is not None:
                item.name = name
            if description is not None:
                item.description = description
            if quantity is not None:
                item.quantity = quantity
            if category is not None:
                item.category = category
            if is_consumable is not None:
                item.is_consumable = is_consumable
            if reorder_level is not None: # Assuming 0 is a valid reorder_level
                item.reorder_level = reorder_level
            if consumption_rate is not None: # Assuming 0 is a valid consumption_rate
                item.consumption_rate = consumption_rate

            db.commit()
            db.refresh(item)
        return item
    except Exception as e:
        db.rollback()
        raise e
    # finally:
        # db.close()

def delete_item(db: Session, item_id: int) -> bool:
    """
    Retrieves the item by item_id. If found, deletes all associated lending records
    and then deletes the item. Commits to the database.
    Returns True if deletion was successful, False otherwise.
    """
    try:
        item = db.query(Item).filter(Item.id == item_id).first()
        if item:
            # Delete associated lending records first
            db.query(LendingRecord).filter(LendingRecord.item_id == item_id).delete(synchronize_session=False)
            # Now delete the item
            db.delete(item)
            db.commit()
            return True
        return False # Item not found
    except Exception as e:
        db.rollback()
        # Optionally re-raise or log the exception
        # print(f"Error deleting item {item_id}: {e}") # For debugging
        return False
    # finally:
        # db.close() # Session managed by caller

# --- LendingRecord CRUD Functions ---

def lend_item(db_session: Session, item_id: int, borrower_name: str, due_date: date) -> LendingRecord | None:
    """
    Creates a new LendingRecord object.
    """
    new_lending_record = LendingRecord(
        item_id=item_id,
        borrower_name=borrower_name,
        lent_date=date.today(),
        due_date=due_date
    )
    try:
        db_session.add(new_lending_record)
        db_session.commit()
        db_session.refresh(new_lending_record)
        return new_lending_record
    except Exception:
        db_session.rollback()
        raise

def return_item(db_session: Session, lending_record_id: int, returned_date: date | None = None) -> LendingRecord | None:
    """
    Marks an item as returned by setting the returned_date.
    """
    record = db_session.query(LendingRecord).filter(LendingRecord.id == lending_record_id).first()
    if record:
        record.returned_date = returned_date if returned_date else date.today()
        try:
            db_session.commit()
            db_session.refresh(record)
            return record
        except Exception:
            db_session.rollback()
            raise
    return None

def get_lending_record_by_id(db_session: Session, record_id: int) -> LendingRecord | None:
    """
    Queries for a LendingRecord with the given record_id.
    """
    return db_session.query(LendingRecord).filter(LendingRecord.id == record_id).first()

def get_all_lending_records(db_session: Session) -> list[LendingRecord]:
    """
    Queries for all LendingRecord objects.
    """
    return db_session.query(LendingRecord).all()

def get_lent_items(db_session: Session) -> list[LendingRecord]:
    """
    Queries for LendingRecord objects where returned_date is None.
    """
    return db_session.query(LendingRecord).filter(LendingRecord.returned_date == None).all()

def get_overdue_items(db_session: Session) -> list[LendingRecord]:
    """
    Queries for LendingRecord objects where returned_date is None AND due_date is before the current date.
    """
    return db_session.query(LendingRecord).filter(
        LendingRecord.returned_date == None,
        LendingRecord.due_date < date.today()
    ).all()

# --- Consumable-specific functions ---
def consume_item(db: Session, item_id: int, quantity_to_consume: int) -> Item | None:
    """
    Consumes a specified quantity of a consumable item.
    - Checks if the item is consumable.
    - Checks if there is enough quantity.
    - Decreases the quantity if valid.
    Returns the updated item, or the original item if checks fail (with a message implied), or None if not found.
    """
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        # print(f"Debug: Item ID {item_id} not found for consumption.") # For server-side logging
        return None # Item not found

    if not item.is_consumable:
        # print(f"Debug: Item '{item.name}' (ID: {item_id}) is not consumable.")
        return item # Indicate not consumable by returning item unchanged (or raise error/return specific code)

    if item.quantity < quantity_to_consume:
        # print(f"Debug: Not enough quantity of '{item.name}' (ID: {item_id}) to consume. Available: {item.quantity}, Requested: {quantity_to_consume}")
        return item # Indicate not enough quantity by returning item unchanged

    try:
        item.quantity -= quantity_to_consume
        db.commit()
        db.refresh(item)
        return item
    except Exception as e:
        db.rollback()
        # print(f"Error consuming item {item_id}: {e}") # For server-side logging
        raise # Or return None/item to indicate failure


if __name__ == '__main__':
    print("--- Testing Item CRUD functions (with session management) ---")
    # Ensure schema is created
    from database.schema import Base
    Base.metadata.create_all(bind=engine)

    # Using a single session for the main test block
    with SessionLocal() as db_for_tests:
        try:
            # Clean up existing items and records for a fresh test run
            print("\n--- Pre-Test Cleanup ---")
            # Delete all lending records first
            all_records_before_test = get_all_lending_records(db_for_tests)
            for rec in all_records_before_test:
                db_for_tests.delete(rec)
            db_for_tests.commit()
            print(f"Deleted {len(all_records_before_test)} existing lending records.")

            # Delete all items by calling the refactored delete_item
            all_existing_items = get_all_items(db_for_tests) # Pass session
            print(f"Found {len(all_existing_items)} items before item cleanup.")
            for existing_item in all_existing_items:
                delete_item(db_for_tests, existing_item.id) # Pass session
            # delete_item now commits, so no extra commit here for item deletions needed.
            print(f"Attempted deletion of {len(all_existing_items)} existing items.")

            # Verify cleanup
            print("\n--- Initial Item State Verification ---")
            initial_items = get_all_items(db_for_tests)
            print(f"Found {len(initial_items)} items initially: {[item.id for item in initial_items]}")
            assert len(initial_items) == 0, f"Expected 0 items, found {len(initial_items)}"

            initial_records = get_all_lending_records(db_for_tests)
            assert len(initial_records) == 0, f"Expected 0 records, found {len(initial_records)}"


            print("\n--- Testing Item CRUD (with session) ---")
            item1 = add_item(db_for_tests, name="Laptop Pro", description="High-end laptop", quantity=5, category="Electronics", is_consumable=False)
            item2 = add_item(db_for_tests, name="Office Chair", description="Ergonomic chair", quantity=10, category="Furniture")
            # Add a consumable item
            item_consumable = add_item(db_for_tests, name="Printer Paper", description="A4 Ream", quantity=50, category="Supplies",
                                       is_consumable=True, reorder_level=10, consumption_rate=1)

            print(f"Added item 1: {item1.name} (ID: {item1.id}), Consumable: {item1.is_consumable}")
            print(f"Added item 2: {item2.name} (ID: {item2.id})")
            print(f"Added Consumable Item: {item_consumable.name} (ID: {item_consumable.id}), Qty: {item_consumable.quantity}, RL: {item_consumable.reorder_level}")
            assert item_consumable.is_consumable is True

            retrieved_item1 = get_item_by_id(db_for_tests, item1.id)
            print(f"Retrieved item 1: {retrieved_item1.name if retrieved_item1 else 'Not Found'}")
            assert retrieved_item1 is not None and retrieved_item1.id == item1.id

            all_items_after_add = get_all_items(db_for_tests)
            print(f"Total items after adding: {len(all_items_after_add)}")
            assert len(all_items_after_add) == 3 # Laptop, Chair, Paper

            updated_item1 = update_item_details(db_for_tests, item1.id, quantity=3, description="High-end laptop (updated desc)")
            print(f"Updated item 1: Qty={updated_item1.quantity}, Desc='{updated_item1.description}'")
            assert updated_item1.quantity == 3

            # Update consumable properties
            updated_consumable = update_item_details(db_for_tests, item_consumable.id, reorder_level=15, consumption_rate=2)
            assert updated_consumable.reorder_level == 15
            assert updated_consumable.consumption_rate == 2
            print(f"Updated Consumable Item: {updated_consumable.name}, RL: {updated_consumable.reorder_level}, CR: {updated_consumable.consumption_rate}")

            print("\n--- Testing consume_item ---")
            # 1. Consume non-consumable item
            print(f"Attempting to consume non-consumable item '{item1.name}' (ID: {item1.id})")
            consumed_non_consumable_item = consume_item(db_for_tests, item1.id, 1)
            assert consumed_non_consumable_item is not None and consumed_non_consumable_item.id == item1.id
            assert consumed_non_consumable_item.quantity == 3 # Quantity should be unchanged
            print(f"  '{item1.name}' quantity after attempt: {consumed_non_consumable_item.quantity} (should be unchanged)")

            # 2. Consume more than available
            original_consumable_qty = item_consumable.quantity
            print(f"Attempting to consume {original_consumable_qty + 5} of '{item_consumable.name}' (ID: {item_consumable.id}), Available: {original_consumable_qty}")
            consumed_too_much = consume_item(db_for_tests, item_consumable.id, original_consumable_qty + 5)
            assert consumed_too_much is not None and consumed_too_much.id == item_consumable.id
            assert consumed_too_much.quantity == original_consumable_qty # Quantity should be unchanged
            print(f"  '{item_consumable.name}' quantity after attempt: {consumed_too_much.quantity} (should be unchanged)")

            # 3. Successful consumption
            qty_to_consume = 10
            expected_qty_after_consume = original_consumable_qty - qty_to_consume
            print(f"Attempting to consume {qty_to_consume} of '{item_consumable.name}' (ID: {item_consumable.id})")
            successfully_consumed_item = consume_item(db_for_tests, item_consumable.id, qty_to_consume)
            assert successfully_consumed_item is not None
            assert successfully_consumed_item.id == item_consumable.id
            assert successfully_consumed_item.quantity == expected_qty_after_consume
            print(f"  '{item_consumable.name}' quantity after successful consumption: {successfully_consumed_item.quantity} (expected: {expected_qty_after_consume})")

            # 4. Consume item not found
            print("Attempting to consume non-existent item ID 999")
            non_existent_consumed = consume_item(db_for_tests, 999, 1)
            assert non_existent_consumed is None
            print("  Attempt to consume non-existent item returned None as expected.")


            print("\n--- Testing LendingRecord CRUD (with session) ---")
            due_date_future = date.today() + timedelta(days=7)
            lending_record1 = lend_item(db_for_tests, item_id=item1.id, borrower_name="Alice Wonderland", due_date=due_date_future)
            print(f"Lent item '{item1.name}' to {lending_record1.borrower_name}, Record ID: {lending_record1.id}")

            due_date_past = date.today() - timedelta(days=2)
            lending_record_overdue = lend_item(db_for_tests, item_id=item2.id, borrower_name="Bob The Builder", due_date=due_date_past)
            print(f"Lent item '{item2.name}' to {lending_record_overdue.borrower_name} (Overdue), Record ID: {lending_record_overdue.id}")

            all_records = get_all_lending_records(db_for_tests)
            print(f"Total lending records: {len(all_records)}")
            assert len(all_records) == 2

            lent_items_records = get_lent_items(db_for_tests)
            print(f"Currently lent items: {len(lent_items_records)}")
            assert len(lent_items_records) == 2

            overdue_items_records = get_overdue_items(db_for_tests)
            print(f"Overdue items: {len(overdue_items_records)}")
            assert len(overdue_items_records) == 1

            returned_record = return_item(db_for_tests, lending_record_id=lending_record1.id, returned_date=date.today())
            print(f"Item for record ID {lending_record1.id} returned on {returned_record.returned_date}.")
            assert returned_record.returned_date == date.today()

            lent_items_after_return = get_lent_items(db_for_tests)
            print(f"Lent items after one return: {len(lent_items_after_return)}")
            assert len(lent_items_after_return) == 1
            assert lent_items_after_return[0].id == lending_record_overdue.id


            print("\n--- Cleaning up test data (with session) ---")
            # Delete remaining lending records (lending_record_overdue)
            # Although delete_item for item2 will also take care of it.
            db_for_tests.query(LendingRecord).filter(LendingRecord.item_id == item2.id).delete()
            db_for_tests.commit()

            # Then delete items
            delete_success1 = delete_item(db_for_tests, item1.id)
            delete_success2 = delete_item(db_for_tests, item2.id)
            delete_success_consumable = delete_item(db_for_tests, item_consumable.id)
            print(f"Deletion status: Item1({delete_success1}), Item2({delete_success2}), Consumable({delete_success_consumable})")
            assert delete_success1, "Item 1 deletion failed"
            assert delete_success2, "Item 2 deletion failed"
            assert delete_success_consumable, "Consumable Item deletion failed"

            final_items_check = get_all_items(db_for_tests)
            print(f"Items remaining after cleanup: {len(final_items_check)}")
            assert len(final_items_check) == 0

            final_records_check = get_all_lending_records(db_for_tests)
            print(f"Lending records remaining after cleanup: {len(final_records_check)}")
            assert len(final_records_check) == 0

        except Exception as e:
            print(f"An error occurred during testing: {e}")
            import traceback
            traceback.print_exc()
        # No finally db_for_tests.close() needed due to 'with' statement

    print("--- CRUD and Lending function testing complete (with session) ---")
