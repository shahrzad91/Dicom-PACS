# DICOM PACS Client

This repository contains a small, focused Python module for:

- Creating DICOM files from 2D NumPy arrays (grayscale images)
- Sending DICOM files to a PACS server using C-STORE (Storage SCU)

It is built on top of **pydicom**, **pynetdicom**, and **NumPy**.

---

## Features

- Create a valid DICOM file (Digital Mammography X-Ray Image Storage – For Presentation)
- Set basic patient and study information (ID, name, accession number, study date)
- Scale images to 14-bit depth stored in 16-bit container
- Send DICOM files to a PACS using:
  - C-ECHO (connection test)
  - C-STORE (image transfer)

---

## 📁 Project Structure

```text
dicom-pacs-client/
├─ src/
│  └─ dicom_pacs_client.py   # Main module: create_dicom_from_array + send_to_pacs
├─ requirements.txt          # Python dependencies
└─ README.md
