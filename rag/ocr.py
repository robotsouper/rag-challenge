import os
import easyocr


def ocr(image_folder, output_file):
    reader = easyocr.Reader(['en']) 
    
    with open(output_file, 'w', encoding='utf-8') as out_f:
        for filename in sorted(os.listdir(image_folder)):
            filepath = os.path.join(image_folder, filename)
            if not filename.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.webp')):
                continue
            try:
                result = reader.readtext(filepath, detail=0)
                text = ' '.join(result).strip()
                out_f.write(text + '\n')
                print(f"OCR done: {filename}")
            except Exception as e:
                print(f"Error processing {filename}: {e}")



ocr("data/images", "data/manual/image_info.txt")
