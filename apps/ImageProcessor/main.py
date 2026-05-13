from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers.basic_transforms_router import router as basic_transforms_router
from routers.geometric_transforms_router import router as geometric_transforms_router
from routers.color_transforms_router import router as color_transforms_router
from routers.composite_transforms_router import router as composite_transforms_router
from routers.filter_transforms_router import router as filter_transforms_router
from routers.metadata_transforms_router import router as metadata_transforms_router
from fastapi.routing import APIRoute 
app = FastAPI(
    title="Image Processor API",
    description="API for advanced image processing features",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    basic_transforms_router, prefix="/api/v1/basic", tags=["Basic Transforms"]
)
app.include_router(
    geometric_transforms_router,
    prefix="/api/v1/geometric",
    tags=["Geometric Transforms"],
)

app.include_router(
    color_transforms_router, prefix="/api/v1/color", tags=["Color Transforms"]
)

app.include_router(
    composite_transforms_router,
    prefix="/api/v1/composite",
    tags=["Composite Transforms"],
)

app.include_router(
    filter_transforms_router, prefix="/api/v1/filter", tags=["Filter Transforms"]
)
app.include_router(
    metadata_transforms_router, prefix="/api/v1/metadata", tags=["Metadata Transforms"]
)


@app.get("/health", tags=["System"])
async def health_check():
    """Provide basic health check endpoint."""
    return {"status": "healthy"}

# @app.on_event("startup")  
# async def startup_event():  
#     """Print all available API endpoints"""
#     print("\n" + "="*80)  
#     print(f"{'IMAGE PROCESSOR API ENDPOINTS':^80}")  
#     print("="*80)  
    
#     # Collect and sort all routes
#     routes = []  
    
#     # Get routes directly from app
#     for route in app.routes:  
#         if isinstance(route, APIRoute):  
#             routes.append({  
#                 "path": route.path,  
#                 "method": list(route.methods)[0] if route.methods else "GET",  
#                 "name": route.name,  
#                 "tags": getattr(route, "tags", [""])[0] if hasattr(route, "tags") else ""  
#             })  
    
#     # Sort by path
#     routes.sort(key=lambda x: x["path"])  
    
#     # Group by tags
#     tag_groups = {}  
#     for route in routes:  
#         tag = route["tags"]  
#         if tag not in tag_groups:  
#             tag_groups[tag] = []  
#         tag_groups[tag].append(route)  
    
#     # Print grouped routes
#     for tag, tag_routes in sorted(tag_groups.items()):  
#         print(f"\n[{tag}]")  
#         print("-" * 80)  
#         for route in tag_routes:  
#             print(f"{route['method']:<7} {route['path']:<50} {route['name']}")  
    
#     print("\n" + "="*80)  
#     print(f"{'Server is running at: http://0.0.0.0:8100':^80}")  
#     print(f"{'API documentation: http://0.0.0.0:8100/docs':^80}")  
#     print("="*80 + "\n")  




if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8006)
