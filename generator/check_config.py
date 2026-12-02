from config import *

print("Model:", MODEL)
print("Batch size:", BATCH_SIZE)

for category, path in OUTPUT_FILES.items():
    print(f"{category}: {path}")
    print("File exists:", path.exists())