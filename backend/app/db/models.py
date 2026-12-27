import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import declarative_base, relationship, selectinload

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=True)
    address = Column(Text, nullable=True)
    diet = Column(String, default="nonveg") # veg, jain, eggetarian, nonveg
    allergens = Column(JSON, default=list) # list of strings
    city = Column(String, default="Bengaluru")
    budget = Column(Float, default=500.0)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    carts = relationship("Cart", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String, index=True, nullable=False)
    cuisine = Column(String, index=True, nullable=False)
    city = Column(String, index=True, nullable=False)
    rating = Column(Float, default=0.0)
    delivery_fee = Column(Float, default=0.0)
    delivery_time_min = Column(Integer, default=30)
    is_open = Column(Boolean, default=True)
    description = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    price_band = Column(Integer, default=2)
    open_hours = Column(String, nullable=True)

    dishes = relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    name = Column(String, index=True, nullable=False)
    price = Column(Float, nullable=False)
    category = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    is_vegetarian = Column(Boolean, default=False)
    is_vegan = Column(Boolean, default=False)
    is_gluten_free = Column(Boolean, default=False)
    is_halal = Column(Boolean, default=False)
    veg_type = Column(String, default="veg") # veg, egg, nonveg
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer, default=2)
    prep_minutes = Column(Integer, default=15)
    rating = Column(Float, default=0.0)
    allergens = Column(JSON, default=list)

    restaurant = relationship("Restaurant", back_populates="dishes")
    cart_items = relationship("CartItem", back_populates="dish", cascade="all, delete-orphan")


class Cart(Base):
    __tablename__ = "carts"

    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    user = relationship("User", back_populates="carts")
    restaurant = relationship("Restaurant")
    items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan", lazy="selectin")



class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(String, primary_key=True)
    cart_id = Column(String, ForeignKey("carts.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    special_instructions = Column(Text, nullable=True)

    cart = relationship("Cart", back_populates="items")
    dish = relationship("Dish", back_populates="cart_items", lazy="selectin")



class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    total_amount = Column(Float, nullable=False)
    status = Column(String, default="PLACED") # PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED, CANCELLED
    delivery_address = Column(Text, nullable=False)
    cart_hash = Column(String, nullable=True)
    eta_mins = Column(Integer, default=30)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    user = relationship("User", back_populates="orders")
    restaurant = relationship("Restaurant")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", lazy="selectin")
    confirmation = relationship("OrderConfirmation", back_populates="order", uselist=False, cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(String, primary_key=True)
    order_id = Column(String, ForeignKey("orders.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)
    special_instructions = Column(Text, nullable=True)

    order = relationship("Order", back_populates="items")


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(String, primary_key=True)
    order_id = Column(String, ForeignKey("orders.id"), nullable=False)
    confirmation_code = Column(String, unique=True, nullable=False)
    status = Column(String, default="pending") # pending, confirmed, used, expired
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    order = relationship("Order", back_populates="confirmation")

