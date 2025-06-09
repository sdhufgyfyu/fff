from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean, Date, ForeignKey
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
import datetime

# Define the base class
Base = declarative_base()

# Define the Item table
class Item(Base):
    __tablename__ = 'items'

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    quantity = Column(Integer, default=1)
    category = Column(String)
    is_consumable = Column(Boolean, default=False)
    reorder_level = Column(Integer, nullable=True)  # For consumables
    consumption_rate = Column(Integer, nullable=True) # For consumables (e.g., units per day/week)

    # Relationship to LendingRecord (optional, but good for ORM features)
    lending_records = relationship("LendingRecord", back_populates="item")

# Define the LendingRecord table
class LendingRecord(Base):
    __tablename__ = 'lending_records'

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey('items.id'), nullable=False)
    borrower_name = Column(String, nullable=False)
    lent_date = Column(Date, default=datetime.date.today)
    due_date = Column(Date, nullable=False)
    returned_date = Column(Date, nullable=True)

    # Relationship to Item (optional, but good for ORM features)
    item = relationship("Item", back_populates="lending_records")

# Define the database engine (SQLite in the 'database' directory)
DATABASE_URL = "sqlite:///database/inventory.db"
engine = create_engine(DATABASE_URL)

# Create all tables in the database
Base.metadata.create_all(engine)

if __name__ == '__main__':
    # You can add some basic test/setup code here if needed
    print("Database schema created and tables initialized.")
    # Example: Add a sample item
    # from sqlalchemy.orm import sessionmaker
    # SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    # db = SessionLocal()
    # new_item = Item(name="Laptop", description="A development laptop", quantity=5, category="Electronics")
    # db.add(new_item)
    # db.commit()
    # print(f"Added item: {new_item.name}")
    # db.close()
