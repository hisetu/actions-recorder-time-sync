#!/usr/bin/env python3
"""
錄音筆時間同步工具 (macOS)
Actions Semiconductor AT6826 USB recorder - Set RTC time via vendor SCSI command

Protocol (reverse-engineered from Hardware.dll):
  - SCSI vendor CDB opcode: 0xB0
  - CDB[2-5] = time data bytes 0-3
  - CDB[7] = transfer length (7)
  - 7 bytes OUT: [year_hi, year_lo, month, day, hour, min, sec]
  - Wrapped in USB BOT (CBW/CSW)
"""

import struct
import time
import sys
import usb.core
import usb.util

VID = 0x10D6  # Actions Semiconductor
PID = 0x1101  # HS USB FlashDisk

# USB BOT constants
CBW_SIGNATURE = b'USBC'
CSW_SIGNATURE = b'USBS'
CBW_TAG = 0x12345678

EP_OUT = 0x02  # Bulk OUT
EP_IN  = 0x81  # Bulk IN


def build_cbw(data_len, direction_in, cdb_bytes):
    """Build a USB BOT Command Block Wrapper."""
    flags = 0x80 if direction_in else 0x00
    cb_len = len(cdb_bytes)
    # Pad CDB to 16 bytes
    cdb_bytes = cdb_bytes + b'\x00' * (16 - cb_len)
    cbw = struct.pack('<4sIIBBB',
        CBW_SIGNATURE,
        CBW_TAG,
        data_len,       # dCBWDataTransferLength
        flags,          # bmCBWFlags
        0,              # bCBWLUN
        cb_len,         # bCBWCBLength
    ) + cdb_bytes
    return cbw


def parse_csw(data):
    """Parse USB BOT Command Status Wrapper."""
    if len(data) < 13:
        return None
    sig, tag, residue, status = struct.unpack('<4sIIB', data[:13])
    if sig != CSW_SIGNATURE:
        return None
    return {'tag': tag, 'residue': residue, 'status': status}


def set_time(dev, year, month, day, hour, minute, second):
    """Send SET_TIME command to recorder."""
    year_hi = (year >> 8) & 0xFF
    year_lo = year & 0xFF
    time_data = bytes([year_hi, year_lo, month, day, hour, minute, second])

    # Build CDB: opcode 0xB0, time bytes in CDB[2-5], transfer len in CDB[7]
    cdb = bytearray(16)
    cdb[0] = 0xB0           # vendor SCSI opcode
    cdb[1] = 0x00
    cdb[2] = time_data[0]   # year_hi
    cdb[3] = time_data[1]   # year_lo
    cdb[4] = time_data[2]   # month
    cdb[5] = time_data[3]   # day
    cdb[7] = 0x07           # transfer length

    # Build CBW: 7 bytes OUT
    cbw = build_cbw(7, False, bytes(cdb))

    print(f"Setting time to: {year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}")
    print(f"Time data (7 bytes): {time_data.hex()}")
    print(f"CDB: {bytes(cdb[:10]).hex()}")
    print(f"CBW ({len(cbw)} bytes): {cbw.hex()}")

    # Phase 1: Send CBW
    written = dev.write(EP_OUT, cbw, timeout=5000)
    print(f"CBW sent: {written} bytes")

    # Phase 2: Send data (7 bytes of time)
    written = dev.write(EP_OUT, time_data, timeout=5000)
    print(f"Data sent: {written} bytes")

    # Phase 3: Read CSW
    csw_data = dev.read(EP_IN, 13, timeout=5000)
    csw = parse_csw(bytes(csw_data))
    if csw is None:
        print("ERROR: Invalid CSW response")
        return False

    print(f"CSW status: {csw['status']} (0=OK, 1=FAIL, 2=PHASE_ERR)")
    print(f"CSW residue: {csw['residue']}")

    if csw['status'] == 0:
        print("SUCCESS! Time has been set.")
        return True
    else:
        print("FAILED to set time.")
        return False


def main():
    # Find device
    dev = usb.core.find(idVendor=VID, idProduct=PID)
    if dev is None:
        print("ERROR: Recorder not found (VID=0x10D6, PID=0x1101)")
        print("Make sure the recorder is connected via USB.")
        sys.exit(1)

    print(f"Found: {dev.manufacturer or 'N/A'} - {dev.product or 'N/A'}")

    # Detach kernel driver if needed
    if dev.is_kernel_driver_active(0):
        print("Detaching kernel driver...")
        dev.detach_kernel_driver(0)

    # Set configuration and claim interface
    try:
        dev.set_configuration()
    except Exception:
        pass  # may already be set

    usb.util.claim_interface(dev, 0)
    print("Interface claimed.")

    try:
        # Get current time
        now = time.localtime()
        success = set_time(dev, now.tm_year, now.tm_mon, now.tm_mday,
                          now.tm_hour, now.tm_min, now.tm_sec)
    finally:
        usb.util.release_interface(dev, 0)
        # Re-attach kernel driver so disk mounts again
        try:
            dev.attach_kernel_driver(0)
            print("Kernel driver re-attached. Disk should remount shortly.")
        except Exception as e:
            print(f"Note: Could not re-attach kernel driver: {e}")
            print("You may need to unplug and replug the device.")

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
