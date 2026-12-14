# Bluetooth on Windows (listen only)

Pairing and listening are safe. **Never type into, or send data to, the port.**

**This bike is Bluetooth Low Energy: use section 2a.** Its name is `@` followed by ten hex
digits, and it needs no pairing. Only one program can be connected to it at a time.

## 1. Find the module

```powershell
stm32bc bt-info
```

Run it once with the bike off and once with it on. The device that appears only when the
bike is on is the bike.

## 2a. If it is a BLE device

No Windows pairing is needed.

```powershell
stm32bc ble-inspect AA:BB:CC:DD:EE:FF --seconds 15 --label side-idle
```

This lists services, reads readable characteristics and subscribes to notifications. It
never writes a characteristic.

## 2b. If it is a classic SPP module (HC-05 / HC-06 style)

1. Settings → Bluetooth & devices → Add device → Bluetooth. If it does not show, set
   "Bluetooth devices discovery" to **Advanced**.
2. Enter PIN `1234`; if rejected, `0000`.
3. Settings → Bluetooth & devices → More Bluetooth settings → COM Ports. Note the
   **Outgoing** port for the module.
4. `stm32bc ports` shows it as `bluetooth-outgoing`.
5. Listen:

```powershell
stm32bc log COM7 --baud 9600 --label bt-side-idle --seconds 15
```

The baud setting on a Bluetooth COM port is ignored by the radio link.
