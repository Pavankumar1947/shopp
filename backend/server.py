from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
import hashlib
import json
from emergentintegrations.payments.stripe.checkout import StripeCheckout, CheckoutSessionResponse, CheckoutStatusResponse, CheckoutSessionRequest

# Environment variables
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
STRIPE_API_KEY = os.environ.get("STRIPE_API_KEY")

# Initialize FastAPI
app = FastAPI(title="Fashion Store API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database connection
client = None
db = None

# Security
security = HTTPBearer()

# Pydantic models
class User(BaseModel):
    id: str = None
    email: str
    password: str
    name: str
    role: str = "customer"
    created_at: datetime = None

class Product(BaseModel):
    id: str = None
    name: str
    description: str
    price: float
    category: str
    sizes: List[str]
    colors: List[str]
    images: List[str]
    stock: int = 100
    created_at: datetime = None

class CartItem(BaseModel):
    id: str = None
    user_id: str
    product_id: str
    quantity: int
    size: str
    color: str
    added_at: datetime = None

class Order(BaseModel):
    id: str = None
    user_id: str
    items: List[Dict]
    total_amount: float
    status: str = "pending"
    payment_status: str = "pending"
    created_at: datetime = None

class PaymentTransaction(BaseModel):
    id: str = None
    order_id: str
    user_id: str
    session_id: str
    amount: float
    currency: str
    payment_status: str = "pending"
    metadata: Dict = {}
    created_at: datetime = None

# Login models
class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str

# Checkout models
class CheckoutRequest(BaseModel):
    items: List[Dict]
    origin_url: str

@app.on_event("startup")
async def startup_db_client():
    global client, db
    client = AsyncIOMotorClient(MONGO_URL)
    db = client.fashion_store
    
    # Create sample products if none exist
    existing_products = await db.products.count_documents({})
    if existing_products == 0:
        sample_products = [
            {
                "id": str(uuid.uuid4()),
                "name": "Classic White Shirt",
                "description": "Premium cotton white shirt perfect for any occasion",
                "price": 59.99,
                "category": "men",
                "sizes": ["S", "M", "L", "XL"],
                "colors": ["White", "Blue", "Black"],
                "images": ["https://images.unsplash.com/photo-1441984904996-e0b6ba687e04?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDQ2NDF8MHwxfHNlYXJjaHwxfHxjbG90aGluZyUyMGZhc2hpb258ZW58MHx8fHwxNzU0NTM3ODI0fDA&ixlib=rb-4.1.0&q=85"],
                "stock": 100,
                "created_at": datetime.now()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Designer Dress",
                "description": "Elegant designer dress for special occasions",
                "price": 129.99,
                "category": "women",
                "sizes": ["XS", "S", "M", "L"],
                "colors": ["Black", "Red", "Navy"],
                "images": ["https://images.unsplash.com/photo-1495121605193-b116b5b9c5fe?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDQ2NDF8MHwxfHNlYXJjaHwyfHxjbG90aGluZyUyMGZhc2hpb258ZW58MHx8fHwxNzU0NTM3ODI0fDA&ixlib=rb-4.1.0&q=85"],
                "stock": 50,
                "created_at": datetime.now()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Casual Jeans",
                "description": "Comfortable and stylish casual jeans",
                "price": 79.99,
                "category": "men",
                "sizes": ["30", "32", "34", "36"],
                "colors": ["Blue", "Black", "Gray"],
                "images": ["https://images.unsplash.com/photo-1529720317453-c8da503f2051?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDQ2NDF8MHwxfHNlYXJjaHwzfHxjbG90aGluZyUyMGZhc2hpb258ZW58MHx8fHwxNzU0NTM3ODI0fDA&ixlib=rb-4.1.0&q=85"],
                "stock": 75,
                "created_at": datetime.now()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Summer Blouse",
                "description": "Light and airy summer blouse",
                "price": 49.99,
                "category": "women",
                "sizes": ["XS", "S", "M", "L", "XL"],
                "colors": ["White", "Pink", "Yellow"],
                "images": ["https://images.unsplash.com/photo-1519554318711-aaf73ece6ff9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDQ2NDF8MHwxfHNlYXJjaHw0fHxjbG90aGluZyUyMGZhc2hpb258ZW58MHx8fHwxNzU0NTM3ODI0fDA&ixlib=rb-4.1.0&q=85"],
                "stock": 60,
                "created_at": datetime.now()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Kids T-Shirt",
                "description": "Colorful and fun t-shirt for kids",
                "price": 24.99,
                "category": "kids",
                "sizes": ["4", "6", "8", "10", "12"],
                "colors": ["Red", "Blue", "Green", "Yellow"],
                "images": ["https://images.pexels.com/photos/4456815/pexels-photo-4456815.jpeg"],
                "stock": 80,
                "created_at": datetime.now()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Leather Jacket",
                "description": "Premium leather jacket for a sophisticated look",
                "price": 199.99,
                "category": "men",
                "sizes": ["S", "M", "L", "XL"],
                "colors": ["Black", "Brown"],
                "images": ["https://images.unsplash.com/photo-1506629082955-511b1aa562c8?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2Njd8MHwxfHNlYXJjaHwzfHxmYXNoaW9uJTIwYXBwYXJlbHxlbnwwfHx8fDE3NTQ1Mzc4MzZ8MA&ixlib=rb-4.1.0&q=85"],
                "stock": 30,
                "created_at": datetime.now()
            }
        ]
        await db.products.insert_many(sample_products)

@app.on_event("shutdown")
async def shutdown_db_client():
    if client:
        client.close()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    # Simple token verification - in production use JWT
    user = await db.users.find_one({"token": token})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user

# Auth endpoints
@app.post("/api/auth/register")
async def register(user_data: RegisterRequest):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create new user
    user_id = str(uuid.uuid4())
    token = str(uuid.uuid4())
    
    user = {
        "id": user_id,
        "email": user_data.email,
        "password": hash_password(user_data.password),
        "name": user_data.name,
        "role": "customer",
        "token": token,
        "created_at": datetime.now()
    }
    
    await db.users.insert_one(user)
    
    return {
        "message": "User registered successfully",
        "user": {
            "id": user_id,
            "email": user_data.email,
            "name": user_data.name,
            "token": token
        }
    }

@app.post("/api/auth/login")
async def login(login_data: LoginRequest):
    user = await db.users.find_one({"email": login_data.email})
    if not user or user["password"] != hash_password(login_data.password):
        raise HTTPException(status_code=400, detail="Invalid email or password")
    
    # Update token
    token = str(uuid.uuid4())
    await db.users.update_one(
        {"id": user["id"]}, 
        {"$set": {"token": token}}
    )
    
    return {
        "message": "Login successful",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"],
            "token": token,
            "role": user.get("role", "customer")
        }
    }

# Product endpoints
@app.get("/api/products")
async def get_products(category: Optional[str] = None, limit: int = 20):
    filter_query = {}
    if category:
        filter_query["category"] = category
    
    cursor = db.products.find(filter_query).limit(limit)
    products = await cursor.to_list(length=limit)
    
    return {"products": products}

@app.get("/api/products/{product_id}")
async def get_product(product_id: str):
    product = await db.products.find_one({"id": product_id})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return {"product": product}

# Cart endpoints
@app.get("/api/cart")
async def get_cart(current_user = Depends(verify_token)):
    cart_items = await db.cart_items.find({"user_id": current_user["id"]}).to_list(length=100)
    
    # Get product details for each cart item
    enriched_items = []
    for item in cart_items:
        product = await db.products.find_one({"id": item["product_id"]})
        if product:
            enriched_items.append({
                **item,
                "product": product
            })
    
    return {"cart_items": enriched_items}

@app.post("/api/cart/add")
async def add_to_cart(item_data: dict, current_user = Depends(verify_token)):
    # Check if item already exists in cart
    existing_item = await db.cart_items.find_one({
        "user_id": current_user["id"],
        "product_id": item_data["product_id"],
        "size": item_data["size"],
        "color": item_data["color"]
    })
    
    if existing_item:
        # Update quantity
        await db.cart_items.update_one(
            {"id": existing_item["id"]},
            {"$set": {"quantity": existing_item["quantity"] + item_data["quantity"]}}
        )
    else:
        # Add new item
        cart_item = {
            "id": str(uuid.uuid4()),
            "user_id": current_user["id"],
            "product_id": item_data["product_id"],
            "quantity": item_data["quantity"],
            "size": item_data["size"],
            "color": item_data["color"],
            "added_at": datetime.now()
        }
        await db.cart_items.insert_one(cart_item)
    
    return {"message": "Item added to cart successfully"}

@app.delete("/api/cart/remove/{item_id}")
async def remove_from_cart(item_id: str, current_user = Depends(verify_token)):
    result = await db.cart_items.delete_one({"id": item_id, "user_id": current_user["id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    return {"message": "Item removed from cart successfully"}

# Checkout and Payment endpoints
@app.post("/api/checkout/session")
async def create_checkout_session(checkout_data: CheckoutRequest, current_user = Depends(verify_token)):
    if not STRIPE_API_KEY:
        raise HTTPException(status_code=500, detail="Stripe API key not configured")
    
    # Calculate total amount from cart items
    total_amount = 0.0
    order_items = []
    
    for item in checkout_data.items:
        product = await db.products.find_one({"id": item["product_id"]})
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item['product_id']} not found")
        
        item_total = product["price"] * item["quantity"]
        total_amount += item_total
        
        order_items.append({
            "product_id": item["product_id"],
            "name": product["name"],
            "price": product["price"],
            "quantity": item["quantity"],
            "size": item["size"],
            "color": item["color"]
        })
    
    # Create order
    order_id = str(uuid.uuid4())
    order = {
        "id": order_id,
        "user_id": current_user["id"],
        "items": order_items,
        "total_amount": total_amount,
        "status": "pending",
        "payment_status": "pending",
        "created_at": datetime.now()
    }
    await db.orders.insert_one(order)
    
    # Initialize Stripe checkout
    host_url = checkout_data.origin_url
    success_url = f"{host_url}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{host_url}/checkout/cancel"
    webhook_url = f"{host_url}/api/webhook/stripe"
    
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    
    # Create checkout session
    checkout_request = CheckoutSessionRequest(
        amount=total_amount,
        currency="usd",
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "order_id": order_id,
            "user_id": current_user["id"]
        }
    )
    
    session = await stripe_checkout.create_checkout_session(checkout_request)
    
    # Store payment transaction
    payment_transaction = {
        "id": str(uuid.uuid4()),
        "order_id": order_id,
        "user_id": current_user["id"],
        "session_id": session.session_id,
        "amount": total_amount,
        "currency": "usd",
        "payment_status": "pending",
        "metadata": {"order_id": order_id, "user_id": current_user["id"]},
        "created_at": datetime.now()
    }
    await db.payment_transactions.insert_one(payment_transaction)
    
    return {"url": session.url, "session_id": session.session_id}

@app.get("/api/checkout/status/{session_id}")
async def get_checkout_status(session_id: str, current_user = Depends(verify_token)):
    if not STRIPE_API_KEY:
        raise HTTPException(status_code=500, detail="Stripe API key not configured")
    
    # Get payment transaction
    transaction = await db.payment_transactions.find_one({"session_id": session_id, "user_id": current_user["id"]})
    if not transaction:
        raise HTTPException(status_code=404, detail="Payment transaction not found")
    
    # Check Stripe status
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    status_response = await stripe_checkout.get_checkout_status(session_id)
    
    # Update transaction status
    if status_response.payment_status != transaction["payment_status"]:
        await db.payment_transactions.update_one(
            {"session_id": session_id},
            {"$set": {"payment_status": status_response.payment_status}}
        )
        
        # Update order status if payment successful
        if status_response.payment_status == "paid":
            await db.orders.update_one(
                {"id": transaction["order_id"]},
                {"$set": {"status": "confirmed", "payment_status": "paid"}}
            )
            
            # Clear user's cart
            await db.cart_items.delete_many({"user_id": current_user["id"]})
    
    return {
        "status": status_response.status,
        "payment_status": status_response.payment_status,
        "amount_total": status_response.amount_total,
        "currency": status_response.currency
    }

@app.post("/api/webhook/stripe")
async def stripe_webhook(request: Request):
    if not STRIPE_API_KEY:
        raise HTTPException(status_code=500, detail="Stripe API key not configured")
    
    body = await request.body()
    signature = request.headers.get("Stripe-Signature")
    
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    webhook_response = await stripe_checkout.handle_webhook(body, signature)
    
    # Process webhook event
    if webhook_response.event_type == "checkout.session.completed":
        # Update payment transaction and order
        await db.payment_transactions.update_one(
            {"session_id": webhook_response.session_id},
            {"$set": {"payment_status": webhook_response.payment_status}}
        )
        
        transaction = await db.payment_transactions.find_one({"session_id": webhook_response.session_id})
        if transaction:
            await db.orders.update_one(
                {"id": transaction["order_id"]},
                {"$set": {"status": "confirmed", "payment_status": "paid"}}
            )
    
    return {"status": "success"}

# Order endpoints
@app.get("/api/orders")
async def get_orders(current_user = Depends(verify_token)):
    orders = await db.orders.find({"user_id": current_user["id"]}).sort("created_at", -1).to_list(length=50)
    return {"orders": orders}

@app.get("/api/orders/{order_id}")
async def get_order(order_id: str, current_user = Depends(verify_token)):
    order = await db.orders.find_one({"id": order_id, "user_id": current_user["id"]})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return {"order": order}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)