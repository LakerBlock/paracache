from fastapi import FastAPI  
from routers.core_processing_router import router as core_processing_router  
from routers.effects_router import router as effects_router 
from routers.metadata_visualization_router import router as metadata_visualization_router 

app = FastAPI()  

app.include_router(core_processing_router, prefix="/api/v1/core", tags=["CoreProcessing"])  

app.include_router(effects_router, prefix="/api/v1/effects", tags=["AudioEffects"])  

app.include_router(metadata_visualization_router, prefix="/api/v1", tags=["Metadata and Visualization"])  

if __name__ == "__main__":  
    import uvicorn  
    uvicorn.run(app, host="0.0.0.0" , port=8007)  