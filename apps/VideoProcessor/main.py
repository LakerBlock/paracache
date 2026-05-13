from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers.basic_transforms_router import router as basic_transforms_router
from routers.audio_manipulation_router import router as audio_manipulation_router
from routers.enhancement_effects_router import router as enhancement_effects_router
from routers.advanced_editing_router import router as advanced_editing_router
from routers.compression_optimization_router import router as compression_optimization_router
from routers.analysis_extraction_router import router as analysis_extraction_router

app = FastAPI(
    title="Video Processing API",
    description="API for comprehensive video processing operations",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(basic_transforms_router)
app.include_router(audio_manipulation_router)
app.include_router(enhancement_effects_router)
app.include_router(advanced_editing_router)
app.include_router(compression_optimization_router)
app.include_router(analysis_extraction_router)

@app.get("/")
async def root():
    return {"message": "Welcome to the Video Processing API. See /docs for documentation."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008)