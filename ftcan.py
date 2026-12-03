"""
FTCAN Protocol Helpers

Contains:
- FTCAN Constraints
- CAN ID construction
- Payload construction
- Payload decoding
"""

## CAN ID

## Bit Lengths
PTID_BITS = 10
UID_BITS = 5

PROUCT_ID_BITS = PTID_BITS + UID_BITS ## 15 bits
DATA_FIELD_ID_BITS = 3
MESSAGE_ID_BITS = 11

## Bit Shifts for ID
MESSAGE_ID_SHIFT = 0
DATA_FIELD_ID_SHIFT = MESSAGE_ID_BITS
PRODUCT_ID_SHIFT = DATA_FIELD_ID_BITS + MESSAGE_ID_BITS

## Product ID Values
PTID = 0x0280 ## Product Type ID for FT500
UID = 0x00 ## Unique ID for single ECU system

## Data Field ID Values
STANDARD_CAN = 0x00
STANDARD_CAN_BUS_CONVERTER = 0x01
FTCAN_2_0 = 0x02
FTCAN_2_0_BUS_CONVERTER = 0x03

## Message ID Values
CUSTOM_MESSAGE_ID = 0x500

## CAN ID Structure
## FTCAN uses a 29-bit CAN ID structure
## Consists of 3 fields:
## Product ID -- 15 bits -- bits 28 to 14
## Data Field ID -- 3 bits -- bits 13 to 11
## Message ID -- 11 bits -- bits 10 to 0

## Product ID (15 bits)
## Identifies what is sending the message
## Consists of Product Type ID (PTID) and Unique ID (UID)
## PTID for FT500 is 0x280 and is always 10 bits
## UID is 0x00 because there is only 1 ECU and is always 5 bits

def build_product_id(ptid: int, uid: int) -> int:
    if not (0 <= ptid <= (1 << PTID_BITS)):
        raise ValueError("Product Type ID must be 10 bits -- ftcan.py -- build_product_id() -- ptid")
    if not (0 <= uid <= (1 << UID_BITS)):
        raise ValueError("Unique ID must be 5 bits -- ftcan.py -- build_product_id() -- uid")
    return (ptid << UID_BITS) | uid

## Data Field ID (3 bits)
## Identifies the structure of the data being sent
## 4 ways data can be structured:
## 1. 0x00 -- Standard CAN data field
## 2. 0x01 -- Standard CAN data field coming from/going to a bus converter
## 3. 0x02 -- FTCAN 2.0 data field
## 4. 0x03 -- FTCAN 2.0 data field coming from/going to a bus
## This implementation will only send FTCAN 2.0 data fields -- 0x02

def build_data_field_id() -> int: ## Simple now, but will be developed later
    return FTCAN_2_0

## Message ID (11 bits)
## Identifies the data in the DATA FIELD
## Consists of Response and Message Code
## Response is 1 bit -- 0 for request, 1 for response
## Unclear about response right now
## Message Code is 10 bits -- identifies what data is being sent
## Message Code tells how data is structure in the payload
## For segmented data also includes segment number
## This implementation will use a custom Message ID -- 0x500

def build_message_id() -> int: ## Simple now, but will be developed later
    return CUSTOM_MESSAGE_ID

## Full CAN ID Construction
def build_can_id(x) -> str:
    if x == 'default':
        product_id = build_product_id(PTID, UID)
        data_field_id = build_data_field_id()
        message_id = build_message_id()
    
        can_id = (product_id << PRODUCT_ID_SHIFT) | (data_field_id << DATA_FIELD_ID_SHIFT) | (message_id << MESSAGE_ID_SHIFT)
    
        return can_id
    else:
        raise ValueError("Send 'default' as argument -- ftcan.py -- build_can_id()")
    
## Payload

## Payload is the data being sent in the CAN frame with the CAN ID
## Payload can be up to 8 bytes in length for standard CAN frames
## This implementation will send single-frame payloads -- no segmentation
## Data will follow the FT CAN 2.0 standard for single-frame payloads
## The first byte is the control byte alwyas 0xFF to indicare a single frame
## According to the custom Message ID the payload will be arrange as follws:
## Byte 0: Control Byte -- 0xFF
## Byte 1: MeasureID
## Byte 2: DataID
## Byte 3-4: Data (2 bytes)
## Byte 5-7: Reserved -- 0x00



def build_data(name: str, value) -> bytes:
    
    measureID_bank = {
        "rpm":  0x84,
        "speed": 0x7E,
        "engine_temp": 0x08,
        "oil_pressure": 0x0A,
        "oil_temp": 0x12,
        "fuel_level": 0x00C,
    }

    dataID_bank = {
        "rpm":  0x42,
        "speed": 0x3F,
        "engine_temp": 0x04,
        "oil_pressure": 0x05,
        "oil_temp": 0x8C,
        "fuel_level": 0x06,
    }

    multiplier_bank = {
        "rpm": 1,
        "speed": 1,
        "engine_temp": 0.1,
        "oil_pressure": 0.001,
        "oil_temp": 0.1,
        "fuel_level": 1
    }

    payload = bytearray(8)
    payload[0] = 0xFF
    payload[1] = measureID_bank[name]
    payload[2] = dataID_bank[name]
    payload[3:5] = int(value / multiplier_bank[name]).to_bytes(2, "big")
    payload[5] = 0x00
    payload[6] = 0x00
    payload[7] = 0x00

    return payload

def parse_can_id(can_id: int) -> dict:

    message_id_mask = (1 << MESSAGE_ID_BITS) - 1
    data_field_id_mask = (1 << DATA_FIELD_ID_BITS) - 1
    product_id_mask = (1 << PROUCT_ID_BITS) - 1


    message_id = (can_id >> MESSAGE_ID_SHIFT) & message_id_mask
    data_field_id = (can_id >> DATA_FIELD_ID_SHIFT) & data_field_id_mask
    product_id = (can_id >> PRODUCT_ID_SHIFT) & product_id_mask

    ptid = product_id >> UID_BITS
    uid = product_id & ((1 << UID_BITS) - 1)

    return {
        "ptid": ptid,
        "uid": uid,
        "data_field_id": data_field_id,
        "message_id": message_id
    }

def parse_payload(payload: bytes) -> dict:
 
    if len(payload) != 8:
        raise ValueError("Payload must be exactly 8 bytes")

    control = payload[0]
    if control != 0xFF:
        raise ValueError("Not an FTCAN single-frame payload")

    measure_id = payload[1]
    data_id = payload[2]
    raw_value = int.from_bytes(payload[3:5], "big")

    return {
        "measure_id": measure_id,
        "data_id": data_id,
        "raw_value": raw_value
    }


def build_snapshot(data: dict) -> bytes:
    payload = bytearray(8)
    payload[0] = 0xFF

    payload[1:3] = int(data["rpm"]).to_bytes(2, "big")
    payload[3:5] = int(data["speed"] * 10).to_bytes(2, "big")
    payload[5:7] = int(data["oil_temp"]).to_bytes(2, "big")
    payload[7] = int(data["fuel_level"])

    return payload

def parse_snapshot(payload: bytes) -> dict:
    return {
        "rpm": int.from_bytes(payload[1:3], "big"),
        "speed": int.from_bytes(payload[3:5], "big") / 10.0,
        "oil_temp": int.from_bytes(payload[5:7], "big"),
        "fuel_level": payload[7]
    }


