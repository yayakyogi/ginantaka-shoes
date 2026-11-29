from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.routers import (
    auth,
    cart,
    catalog,
    me,
    owner_brands,
    owner_categories,
    owner_images,
    owner_products,
)

API_TITLE = "Ginantaka Shoes API"

app = FastAPI(title=API_TITLE, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(owner_categories.router)
app.include_router(owner_brands.router)
app.include_router(owner_products.router)
app.include_router(owner_images.router)
