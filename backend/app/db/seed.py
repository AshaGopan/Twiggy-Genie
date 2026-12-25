import asyncio
import json
import os
import pathlib
import sys
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from dotenv import load_dotenv

# Ensure backend directory is in sys.path
sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent.parent))

from backend.app.db.models import Base, Restaurant, Dish

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    # Fallback to local SQLite if DATABASE_URL is not set
    DATABASE_URL = "sqlite+aiosqlite:///./twiggy_genie.db"
    print(f"DATABASE_URL not set in environment. Using SQLite fallback: {DATABASE_URL}")

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        print("Creating/updating database tables...")
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created successfully.")



async def seed_data():
    data_dir = pathlib.Path(__file__).resolve().parent.parent.parent.parent / "data"
    
    # Locate restaurants json and dishes json in data/ or subfolders
    restaurants_file = None
    dishes_file = None

    for p in data_dir.rglob("*.json"):
        if "restaurant" in p.name.lower():
            restaurants_file = p
        elif "dish" in p.name.lower() or "menu" in p.name.lower():
            dishes_file = p

    if not restaurants_file or not dishes_file:
        # Fallback search by looking at all json files
        json_files = list(data_dir.rglob("*.json"))
        for p in json_files:
            try:
                content = json.load(open(p, encoding="utf-8"))
                if isinstance(content, list) and len(content) > 0:
                    if "cuisine" in content[0] or "delivery_fee" in content[0]:
                        restaurants_file = p
                    elif "restaurant_id" in content[0] or "price" in content[0]:
                        dishes_file = p
            except Exception:
                pass

    if not restaurants_file or not dishes_file:
        print(f"Error: Could not find restaurant and dish JSON files in {data_dir}")
        return

    print(f"Loading restaurants from: {restaurants_file}")
    print(f"Loading dishes from: {dishes_file}")

    restaurants_data = json.load(open(restaurants_file, encoding="utf-8"))
    dishes_data = json.load(open(dishes_file, encoding="utf-8"))

    async with AsyncSessionLocal() as session:
        async with session.begin():
            # Check if already seeded
            from sqlalchemy import select
            existing_rest = await session.execute(select(Restaurant).limit(1))
            if existing_rest.scalar_one_or_none():
                print("Database already contains restaurants. Skipping seed.")
                return

            print(f"Inserting {len(restaurants_data)} restaurants...")
            for r in restaurants_data:
                restaurant = Restaurant(
                    id=str(r.get("id")),
                    name=r.get("name"),
                    cuisine=r.get("cuisine"),
                    city=r.get("city"),
                    rating=float(r.get("rating", 0.0)),
                    delivery_fee=float(r.get("delivery_fee", 0.0)),
                    delivery_time_min=int(r.get("delivery_time_min", 30)),
                    is_open=bool(r.get("is_open", True)),
                    description=r.get("description"),
                    latitude=float(r["latitude"]) if r.get("latitude") is not None else None,
                    longitude=float(r["longitude"]) if r.get("longitude") is not None else None,
                )
                session.add(restaurant)

            print(f"Inserting {len(dishes_data)} dishes...")
            for d in dishes_data:
                dish = Dish(
                    id=str(d.get("id")),
                    restaurant_id=str(d.get("restaurant_id")),
                    name=d.get("name"),
                    price=float(d.get("price", 0.0)),
                    category=d.get("category"),
                    description=d.get("description"),
                    is_vegetarian=bool(d.get("is_vegetarian", False)),
                    is_vegan=bool(d.get("is_vegan", False)),
                    is_gluten_free=bool(d.get("is_gluten_free", False)),
                    is_halal=bool(d.get("is_halal", False)),
                    allergens=d.get("allergens", []),
                )
                session.add(dish)

        await session.commit()
    print("Seeding completed successfully!")


async def main():
    await init_db()
    await seed_data()

    # Verification query
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        rest_count = await session.execute(select(func.count(Restaurant.id)))
        dish_count = await session.execute(select(func.count(Dish.id)))
        print(f"\nVerification -> Restaurants in DB: {rest_count.scalar()}, Dishes in DB: {dish_count.scalar()}")


if __name__ == "__main__":
    asyncio.run(main())
