import io
import requests
import rembg
import numpy as np
from PIL import Image
from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from typing import Dict, Optional

app = FastAPI(title="Background Removal API")

# Cache for rembg sessions
sessions: Dict[str, any] = {}

class ImageUrl(BaseModel):
    url: str

def get_session(model_name: str):
    if model_name not in sessions:
        try:
            sessions[model_name] = rembg.new_session(model_name)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid model name: {model_name}")
    return sessions[model_name]

def remove_background(input_bytes: bytes, model_name: str) -> bytes:
    try:
        session = get_session(model_name)
        # Convert bytes to numpy array
        input_image = Image.open(io.BytesIO(input_bytes))
        input_array = np.array(input_image)
        
        # Apply background removal with the specific session
        output_array = rembg.remove(input_array, session=session)
        
        # Convert back to bytes
        output_image = Image.fromarray(output_array)
        buf = io.BytesIO()
        output_image.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing image: {str(e)}")

@app.post("/remove-bg/file")
async def remove_bg_from_file(
    file: UploadFile = File(...),
    model: str = Query("sam", description="The model to use (e.g., u2net_cloth_seg, isnet-general-use, u2net, u2net_human_seg)")
):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File provided is not an image.")
    
    contents = await file.read()
    output_bytes = remove_background(contents, model)
    
    return Response(content=output_bytes, media_type="image/png")

@app.post("/remove-bg/url")
async def remove_bg_from_url(
    image_data: ImageUrl,
    model: str = Query("u2net_cloth_seg", description="The model to use (e.g., u2net_cloth_seg, isnet-general-use, u2net, u2net_human_seg)")
):
    try:
        response = requests.get(image_data.url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Could not fetch image from URL: {str(e)}")
    
    if "image" not in response.headers.get("Content-Type", ""):
        raise HTTPException(status_code=400, detail="URL does not point to a valid image.")
    
    output_bytes = remove_background(response.content, model)
    
    return Response(content=output_bytes, media_type="image/png")

@app.get("/")
async def health_check():
    return {"status": "healthy", "service": "background-removal"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
