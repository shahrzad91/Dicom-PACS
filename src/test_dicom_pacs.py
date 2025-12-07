"""
Simple test that:
1) Creates a synthetic DICOM file
2) Sends it to a PACS server (Storage SCP)


"""

import numpy as np
from src.dicom_pacs_client import create_dicom_from_array, send_to_pacs


def test_create_and_send():
    
    # 1) Create a simple synthetic image (1024x1024)
    image = np.zeros((1024, 1024), dtype=np.uint16)
    image[256:768, 256:768] = 5000  # bright square in center

    dicom_path = "test_output_pacs.dcm"

    create_dicom_from_array(
        pixel_array=image,
        output_path=dicom_path,
        patient_id="TEST001",
        patient_name="TEST^PATIENT",
        accession_number="ACC-TEST-001",
        study_date=None,  # None → use today's date
    )

    print("[TEST] DICOM file created:", dicom_path)

    
    # 2) Send to PACS (Storage SCP)
    #    Change IP, port, AE Titles based on your PACS
   
    ok, message = send_to_pacs(
        dicom_path=dicom_path,
        pacs_ip="127.0.0.1",     # <--- change here
        pacs_port=104,           # <--- change here
        calling_ae_title="LOCAL_AE",
        called_ae_title="PACS_AE",  # <--- change here
    )

    print("[TEST] PACS send result:", ok, message)


if __name__ == "__main__":
    test_create_and_send()