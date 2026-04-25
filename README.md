# actions-recorder-time-sync

Sync your Mac's clock to USB voice recorders based on **Actions Semiconductor** chipsets (e.g. AT6826).

These cheap recorders ship with a Windows-only time sync tool. This project provides a macOS (and Linux) alternative, reverse-engineered from the original `Hardware.dll`.

## Supported Devices

- USB VID `0x10D6` (Actions Semiconductor), PID `0x1101`
- SCSI INQUIRY reports `USB DISK FOB 2.0`
- Commonly sold as "Kdcat" and various other white-label brands

## Requirements

- Python 3
- [pyusb](https://pypi.org/project/pyusb/) (`pip3 install pyusb`)
- [libusb](https://libusb.info/) (`brew install libusb` on macOS)

## Usage

```bash
sudo python3 sync_time.py
```

`sudo` is required to detach the macOS kernel mass-storage driver and claim the USB interface. The script will:

1. Find the recorder via USB VID/PID
2. Detach the kernel driver (disk temporarily unmounts)
3. Send a vendor SCSI command (`0xB0`) with the current date/time
4. Re-attach the kernel driver (disk remounts)

## How It Works

The recorder's RTC is set via a **vendor-specific SCSI CDB** sent over USB Bulk-Only Transport (BOT):

| Field | Value |
|-------|-------|
| CDB Opcode | `0xB0` |
| CDB[2] | Year high byte |
| CDB[3] | Year low byte |
| CDB[4] | Month |
| CDB[5] | Day |
| CDB[7] | `0x07` (transfer length) |
| Data phase | 7 bytes OUT: `[year_hi, year_lo, month, day, hour, min, sec]` |

This was reverse-engineered from the Windows `Hardware.dll` (2007, MFC42) which uses `DeviceIoControl` with `IOCTL_SCSI_PASS_THROUGH_DIRECT`.

## Notes

- Editing `RECSET.TXT` on the recorder's FAT32 volume does **not** update the hardware RTC. You must use the SCSI vendor command.
- After syncing, new recordings will have correct timestamps in their filenames.
- The script re-attaches the kernel driver automatically. If the disk doesn't remount, unplug and replug the device.

## License

MIT
