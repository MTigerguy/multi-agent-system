"""
Module: create_icon.py
Purpose: Generate Scribe application icon
Created: 2025-01-04

Run this once to generate the icon files.
"""

from PIL import Image, ImageDraw, ImageFont
import os
from pathlib import Path


def create_scribe_icon():
    """Create a quill/feather pen icon for Scribe."""
    
    # Create multiple sizes for ICO file
    sizes = [16, 32, 48, 64, 128, 256]
    images = []
    
    for size in sizes:
        # Create image with transparent background
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Scale factors
        s = size / 256  # Base scale
        
        # Colors
        parchment = (245, 235, 220, 255)      # Warm parchment background
        quill_dark = (70, 50, 30, 255)         # Dark brown for quill
        quill_mid = (139, 90, 43, 255)         # Medium brown
        quill_light = (180, 140, 90, 255)      # Light brown/gold
        ink_blue = (25, 55, 95, 255)           # Deep ink blue
        accent = (180, 150, 100, 255)          # Gold accent
        
        # Draw circular background
        padding = int(10 * s)
        draw.ellipse(
            [padding, padding, size - padding, size - padding],
            fill=parchment,
            outline=quill_mid,
            width=max(1, int(4 * s))
        )
        
        # Draw quill pen (simplified geometric design)
        center_x = size // 2
        center_y = size // 2
        
        # Quill body (diagonal line from bottom-left to top-right)
        quill_start = (int(55 * s), int(200 * s))
        quill_end = (int(200 * s), int(55 * s))
        
        # Draw feather shape (triangular)
        feather_points = [
            (int(180 * s), int(40 * s)),    # Top tip
            (int(220 * s), int(70 * s)),    # Right edge
            (int(140 * s), int(100 * s)),   # Bottom of feather
            (int(120 * s), int(120 * s)),   # Shaft start
            (int(160 * s), int(60 * s)),    # Left edge
        ]
        draw.polygon(feather_points, fill=quill_light, outline=quill_dark, width=max(1, int(2 * s)))
        
        # Draw quill shaft
        shaft_points = [
            (int(120 * s), int(120 * s)),
            (int(130 * s), int(115 * s)),
            (int(70 * s), int(185 * s)),
            (int(60 * s), int(190 * s)),
        ]
        draw.polygon(shaft_points, fill=quill_mid, outline=quill_dark, width=max(1, int(1 * s)))
        
        # Draw nib (pen tip)
        nib_points = [
            (int(60 * s), int(190 * s)),
            (int(70 * s), int(185 * s)),
            (int(50 * s), int(210 * s)),
        ]
        draw.polygon(nib_points, fill=quill_dark)
        
        # Draw ink line (showing it's writing)
        if size >= 48:
            ink_start = (int(50 * s), int(210 * s))
            ink_control = (int(80 * s), int(220 * s))
            ink_end = (int(110 * s), int(200 * s))
            
            # Simple curved line simulation with multiple small lines
            for i in range(10):
                t = i / 10
                x = int((1-t)**2 * ink_start[0] + 2*(1-t)*t * ink_control[0] + t**2 * ink_end[0])
                y = int((1-t)**2 * ink_start[1] + 2*(1-t)*t * ink_control[1] + t**2 * ink_end[1])
                t2 = (i+1) / 10
                x2 = int((1-t2)**2 * ink_start[0] + 2*(1-t2)*t2 * ink_control[0] + t2**2 * ink_end[0])
                y2 = int((1-t2)**2 * ink_start[1] + 2*(1-t2)*t2 * ink_control[1] + t2**2 * ink_end[1])
                draw.line([(x, y), (x2, y2)], fill=ink_blue, width=max(1, int(3 * s)))
        
        # Add feather detail lines
        if size >= 64:
            # Central spine of feather
            draw.line(
                [(int(170 * s), int(55 * s)), (int(130 * s), int(105 * s))],
                fill=quill_dark,
                width=max(1, int(2 * s))
            )
        
        images.append(img)
    
    return images


def save_icons():
    """Save icon files."""
    # Get the resources directory
    resources_dir = Path(__file__).parent / "ui" / "resources"
    resources_dir.mkdir(parents=True, exist_ok=True)
    
    images = create_scribe_icon()
    
    # Save as ICO (Windows icon)
    ico_path = resources_dir / "scribe.ico"
    images[-1].save(
        ico_path,
        format='ICO',
        sizes=[(img.width, img.height) for img in images]
    )
    print(f"Created: {ico_path}")
    
    # Save largest as PNG for other uses
    png_path = resources_dir / "scribe.png"
    images[-1].save(png_path, format='PNG')
    print(f"Created: {png_path}")
    
    # Also save to data folder for easy access
    data_icon = Path(__file__).parent / "data" / "scribe.ico"
    images[-1].save(
        data_icon,
        format='ICO',
        sizes=[(img.width, img.height) for img in images]
    )
    print(f"Created: {data_icon}")
    
    return ico_path


if __name__ == "__main__":
    try:
        from PIL import Image, ImageDraw
        save_icons()
        print("\nIcon created successfully!")
    except ImportError:
        print("PIL/Pillow not installed. Run: pip install Pillow")
