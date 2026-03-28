import cv2
import numpy as np
import requests
import sys

def create_mock_image():
    # Erstellt ein simuliertes Foto eines Kassenzettels auf dunklem Grund
    img = np.zeros((800, 600, 3), dtype=np.uint8)

    # Schräge 4-Punkt Koordinaten für den Beleg
    pts = np.array([[100, 150], [500, 100], [550, 650], [120, 700]], np.int32)
    cv2.fillPoly(img, [pts], (255, 255, 255))

    # Etwas unscharfen Text simulieren, damit CLAHE etwas anrichten kann
    cv2.putText(img, "BELEG KASSE 1", (150, 250), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (50, 50, 50), 3)
    cv2.putText(img, "Auszahlung: 25.00 EUR", (150, 350), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 80), 2)
    cv2.putText(img, "MwSt: 19%", (150, 400), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 80), 2)

    # Als JPEG speichern
    cv2.imwrite("mock_receipt.jpg", img)
    return "mock_receipt.jpg"

def create_blurry_image():
    # Komplett unscharfes Bild erstellen
    img = np.ones((800, 600, 3), dtype=np.uint8) * 100
    # Gaussian blur auf maximal
    blurred = cv2.GaussianBlur(img, (99, 99), 0)
    cv2.imwrite("blurry_receipt.jpg", blurred)
    return "blurry_receipt.jpg"

def test_upload(filename, description):
    print(f"\n--- Testing: {description} ---")
    url = "http://localhost:3000/api/upload"
    try:
        with open(filename, 'rb') as f:
            resp = requests.post(url, files={'file': f})
        print(f"HTTP Status: {resp.status_code}")
        print(f"Response: {resp.json()}")
    except Exception as e:
        print(f"Fehler: {e}")

if __name__ == "__main__":
    import time
    time.sleep(2) # warten bis Server hochgefahren ist

    # Test 1: Guter, quadratischer Beleg (schräg)
    good_img = create_mock_image()
    test_upload(good_img, "Scharfer Beleg mit guten Konturen")

    # Test 2: Unscharfes Bild
    bad_img = create_blurry_image()
    test_upload(bad_img, "Unscharfes Bild (sollte abgelehnt werden)")

    print("\nTests abgeschlossen!")
