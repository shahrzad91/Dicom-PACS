"""
DICOM writer + PACS sender (C-STORE SCU).

This module provides two main functions:

1) create_dicom_from_array:
   - Builds a DICOM file from a 2D NumPy array and some basic patient/study data.
   - Saves the DICOM file to disk.

2) send_to_pacs:
   - Sends an existing DICOM file to a PACS (Storage SCP) using C-ECHO + C-STORE.

Dependencies:
    pip install pydicom pynetdicom numpy
"""

import datetime
import tempfile
from typing import Optional, Tuple

import numpy as np
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    UID,
    ExplicitVRLittleEndian,
    generate_uid,
)
from pydicom import dcmread
from pynetdicom import AE, debug_logger
from pynetdicom.sop_class import (
    DigitalMammographyXRayImageStorageForPresentation,
    Verification,
)


# ---------------------------------------------------------------------
# 1) Create a DICOM file from a 2D image (NumPy array)
# ---------------------------------------------------------------------
def create_dicom_from_array(
    pixel_array: np.ndarray,
    output_path: str,
    patient_id: str,
    patient_name: str,
    accession_number: str,
    study_date: Optional[str] = None,  # "YYYYMMDD"; if None, today's date is used
) -> str:
    """
    Create a DICOM file from a 2D NumPy array and save it to disk.

    Parameters
    ----------
    pixel_array : np.ndarray
        2D grayscale image data (height x width).
    output_path : str
        Path where the DICOM file will be saved, e.g. "output.dcm".
    patient_id : str
        Patient ID, e.g. "12345".
    patient_name : str
        Patient name in DICOM format, e.g. "DOE^JANE".
    accession_number : str
        Accession number string.
    study_date : str, optional
        Study date in "YYYYMMDD" format. If None, today's date is used.

    Returns
    -------
    str
        The output_path for convenience.
    """
    if pixel_array.ndim != 2:
        raise ValueError("pixel_array must be a 2D grayscale image.")

    # If no study date is provided, use today's date
    if study_date is None:
        study_date = datetime.datetime.now().strftime("%Y%m%d")

    # Temporary filename (used internally by FileDataset)
    suffix = ".dcm"
    temp_filename = tempfile.NamedTemporaryFile(suffix=suffix).name

    now = datetime.datetime.now()
    time_str = now.strftime("%H%M%S")
    date_str = now.strftime("%Y%m%d")

    # -------------------------------
    # File Meta Information
    # -------------------------------
    file_meta = FileMetaDataset()
    # SOP Class: Digital Mammography X-Ray Image Storage - For Presentation
    file_meta.MediaStorageSOPClassUID = UID("1.2.840.10008.5.1.4.1.1.1.2")
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.ImplementationClassUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

    # -------------------------------
    # Main DICOM dataset
    # -------------------------------
    ds = FileDataset(
        temp_filename,
        {},
        file_meta=file_meta,
        preamble=b"\0" * 128,
    )

    # UIDs
    ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()

    # Patient / study information
    ds.PatientName = patient_name
    ds.PatientID = patient_id
    ds.AccessionNumber = accession_number

    ds.StudyDate = study_date
    ds.SeriesDate = study_date
    ds.ContentDate = date_str
    ds.ContentTime = time_str
    ds.Modality = "DX"

    # Optional descriptive fields
    ds.Manufacturer = "ExampleManufacturer"
    ds.StudyDescription = "Example Study"
    ds.SeriesDescription = "Example Series"
    ds.BodyPartExamined = "BREAST"

    # -------------------------------
    # Pixel Data
    # -------------------------------
    # If not already 16-bit, scale to 14-bit stored in 16-bit container
    if pixel_array.dtype != np.uint16:
        arr = pixel_array.astype(np.float32)
        max_val = arr.max() if arr.max() > 0 else 1.0
        arr = arr / max_val * (2**14 - 1)
        pixel_array = arr.astype(np.uint16)

    rows, cols = pixel_array.shape
    ds.Rows = rows
    ds.Columns = cols

    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 14
    ds.HighBit = 13
    ds.PixelRepresentation = 0  # unsigned integer
    ds.PixelSpacing = [0.1, 0.1]  # example spacing; adjust for real system
    ds.SliceThickness = 1

    ds.PixelData = pixel_array.tobytes()

    # Transfer syntax flags
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    # Save to disk
    ds.save_as(output_path)
    print(f"[DICOM] File written to: {output_path}")

    return output_path


# ---------------------------------------------------------------------
# 2) Send a DICOM file to PACS (C-STORE SCU)
# ---------------------------------------------------------------------
def send_to_pacs(
    dicom_path: str,
    pacs_ip: str,
    pacs_port: int,
    calling_ae_title: str = "KOEFAXITRON",
    called_ae_title: str = "PACS",
) -> Tuple[bool, str]:
    """
    Send a DICOM file to a PACS (Storage SCP) using C-STORE.

    Parameters
    ----------
    dicom_path : str
        Path to the DICOM file to be sent.
    pacs_ip : str
        IP address of the PACS server, e.g. "127.0.0.1" or "192.168.1.10".
    pacs_port : int
        DICOM port of the PACS server, e.g. 104 or 4242.
    calling_ae_title : str
        AE Title of the local application (SCU).
    called_ae_title : str
        AE Title of the remote PACS (SCP).

    Returns
    -------
    (bool, str)
        success flag, message
    """
    debug_logger()  # comment out if you do not want detailed logs

    # Load the DICOM dataset
    ds = dcmread(dicom_path)

    # Application Entity (local)
    ae = AE(ae_title=calling_ae_title.encode("utf-8"))

    # Contexts: C-ECHO
    ae.add_requested_context(Verification)

    # Contexts: C-STORE for Digital Mammography X-Ray Image Storage - For Presentation
    ae.add_requested_context(DigitalMammographyXRayImageStorageForPresentation)

    # Associate with remote PACS
    assoc = ae.associate(pacs_ip, pacs_port, ae_title=called_ae_title)

    if not assoc.is_established:
        return False, "Association rejected, aborted, or never connected."

    # 1) Optional: C-ECHO to test connectivity
    status = assoc.send_c_echo()
    if not (status and status.Status == 0x0000):
        assoc.release()
        return False, f"C-ECHO failed with status 0x{status.Status:04X}"

    # 2) C-STORE to send the image
    status = assoc.send_c_store(ds)

    if status and status.Status == 0x0000:
        msg = "C-STORE succeeded (status 0x0000)."
        success = True
    elif status:
        msg = f"C-STORE failed with status 0x{status.Status:04X}"
        success = False
    else:
        msg = "No response from PACS (timeout or invalid)."
        success = False

    assoc.release()
    return success, msg


# ---------------------------------------------------------------------
# Example usage (standalone test)
# ---------------------------------------------------------------------
if __name__ == "__main__":
    # Example: create a simple synthetic image and send it to PACS
    img = np.zeros((1024, 1024), dtype=np.uint16)
    img[256:768, 256:768] = 5000  # bright square in the center

    dicom_file = "test_output.dcm"

    create_dicom_from_array(
        pixel_array=img,
        output_path=dicom_file,
        patient_id="12345",
        patient_name="DOE^JANE",
        accession_number="ACC-001",
        study_date=None,  # use today's date
    )

    ok, message = send_to_pacs(
        dicom_path=dicom_file,
        pacs_ip="127.0.0.1",   # replace with your PACS IP
        pacs_port=104,         # replace with your PACS port
        calling_ae_title="KOEFAXITRON",
        called_ae_title="KPACS",  # replace with your PACS AE Title
    )

    print("[PACS SEND]", ok, message)
