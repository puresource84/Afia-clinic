"""Read the patient ID and name from a DICOM file header, without pydicom.

Only what Afia needs to file the image: tags (0010,0010) PatientName and
(0010,0020) PatientID, in explicit- or implicit-VR little endian (what
dental imaging software writes). Anything unexpected returns {} and the
image is filed by the other rules instead.
"""
import struct

LONG_VRS = {b'OB', b'OD', b'OF', b'OL', b'OW', b'SQ', b'UC', b'UN', b'UR', b'UT', b'OV', b'SV', b'UV'}
WANTED = {(0x0010, 0x0010): 'patient_name', (0x0010, 0x0020): 'patient_id'}


def read_patient_tags(data):
    if len(data) < 132 or data[128:132] != b'DICM':
        return {}
    pos, out = 132, {}
    explicit = True
    try:
        while pos + 8 <= len(data):
            group, elem = struct.unpack_from('<HH', data, pos)
            if group > 0x0010:
                break
            vr = data[pos + 4:pos + 6]
            is_explicit = group == 0x0002 or (explicit and vr.isalpha() and vr.isupper())
            if is_explicit:
                if vr in LONG_VRS:
                    length = struct.unpack_from('<I', data, pos + 8)[0]
                    start = pos + 12
                else:
                    length = struct.unpack_from('<H', data, pos + 6)[0]
                    start = pos + 8
            else:
                length = struct.unpack_from('<I', data, pos + 4)[0]
                start = pos + 8
            if length == 0xFFFFFFFF:
                break
            value = data[start:start + length]
            if (group, elem) == (0x0002, 0x0010):
                explicit = value.rstrip(b'\x00 ') != b'1.2.840.10008.1.2'
            key = WANTED.get((group, elem))
            if key:
                text = value.rstrip(b'\x00 ').decode('utf-8', 'replace').strip()
                out[key] = text.replace('^', ' ').strip()
            pos = start + length
    except (struct.error, ValueError):
        return out
    return out
