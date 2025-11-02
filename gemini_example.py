"""Enhanced Gemini API example with thinking config, image config, and Google Search tool.
Matches Google's suggested format for image processing."""

import base64
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load environment variables from .env file
load_dotenv()


def generate(image_path: str = None, image_base64: str = None, prompt: str = None):
    """Generate content using Gemini with advanced features.
    
    Args:
        image_path: Optional path to an image file to analyze
        image_base64: Optional base64-encoded image string (alternative to image_path)
        prompt: Optional custom prompt (defaults based on whether image is provided)
    """
    client = genai.Client(
        api_key=os.environ.get("GEMINI_API_KEY"),
    )
    
    model = "gemini-2.5-pro"
    
    # Prepare content parts
    parts = []
    
    # Add image if provided (matches Google's format: image first, then text)
    if image_base64:
        # Use base64-encoded image (as Google suggests)
        print("Loading image from base64 string...")
        try:
            parts.append(
                types.Part.from_bytes(
                    mime_type="image/jpeg",
                    data=base64.b64decode(image_base64),
                ),
            )
        except Exception as e:
            print(f"ERROR: Failed to decode base64 image: {e}")
            return
    elif image_path:
        # Use file path (convenience method)
        image_file = Path(image_path)
        if not image_file.exists():
            print(f"ERROR: Image file not found at {image_path}")
            return
        
        print(f"Loading image: {image_path}")
        image_bytes = image_file.read_bytes()
        
        # Determine mime type based on file extension
        mime_type = "image/png" if image_path.lower().endswith(".png") else "image/jpeg"
        
        parts.append(
            types.Part.from_bytes(
                mime_type=mime_type,
                data=image_bytes,
            ),
        )
    
    # Add text prompt (after image, as Google suggests)
    if prompt:
        user_input = prompt
    elif image_path or image_base64:
        user_input = "what is this image?"
    else:
        user_input = "What is the latest news about artificial intelligence?"
    
    parts.append(
        types.Part.from_text(text=user_input),
    )
    
    contents = [
        types.Content(
            role="user",
            parts=parts,
        ),
    ]
    
    # Enable Google Search tool for real-time information
    tools = [
        types.Tool(googleSearch=types.GoogleSearch()),
    ]
    
    # Configure generation with thinking budget and image config (as Google suggests)
    try:
        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=-1,  # -1 means unlimited thinking time
            ),
            image_config=types.ImageConfig(
                image_size="1K",
            ),
            tools=tools,
        )
    except AttributeError:
        # Fallback if ImageConfig is not available in this version
        print("Note: ImageConfig not available, using config without it")
        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=-1,
            ),
            tools=tools,
        )
    
    print(f"Model: {model}")
    print(f"Prompt: {user_input}\n")
    print("Response:")
    print("-" * 50)
    
    # Stream the response
    for chunk in client.models.generate_content_stream(
        model=model,
        contents=contents,
        config=generate_content_config,
    ):
        print(chunk.text, end="")


if __name__ == "__main__":
    # Test with a screenshot from the output/screenshots folder
    # You can change this to any image path you want to test
    test_image = "output/screenshots/index.png"
    
    # Option 1: Test with file path (convenient for local files)
    if Path(test_image).exists():
        print(f"Testing with image file: {test_image}\n")
        generate(image_path=test_image)
    else:
        print(f"Image not found: {test_image}")
        print("Running without image...\n")
        generate()
    
    # Option 2: Uncomment below to test with base64-encoded image string
    # (As shown in Google's example)
    # image_base64_string = """YOUR_BASE64_ENCODED_IMAGE_HERE"""
    # generate(image_base64=image_base64_string)

