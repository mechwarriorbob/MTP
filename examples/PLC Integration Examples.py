# PLC Integration Examples - Complete Implementation Guide

import struct
import socket
import time
from pymodbus.client import ModbusTcpClient
from opcua import Client as OPCUAClient
from opcua import ua
import snap7
from pycomm3 import LogixDriver
import threading
import queue
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum


# ==============================================================================
# SECTION 1: PLC PROTOCOL IMPLEMENTATIONS
# ==============================================================================

class PLCType(Enum):
    """Supported PLC types"""
    SIEMENS_S7 = "siemens_s7"
    ALLEN_BRADLEY = "allen_bradley"
    MODBUS_TCP = "modbus_tcp"
    OPCUA = "opcua"
    ETHERNET_IP = "ethernet_ip"


@dataclass
class PLCTag:
    """Represents a PLC tag/address"""
    name: str
    address: str
    data_type: str
    value: Any = None
    timestamp: datetime = None
    quality: str = "GOOD"


# ------------------------------------------------------------------------------
# SIEMENS S7 INTEGRATION (S7-1200, S7-1500, S7-300, S7-400)
# ------------------------------------------------------------------------------

class SiemensS7Client:
    """
    Complete Siemens S7 PLC integration using SNAP7
    
    Supported PLCs:
    - S7-1200
    - S7-1500
    - S7-300
    - S7-400
    """
    
    def __init__(self, ip_address: str, rack: int = 0, slot: int = 1):
        """
        Initialize Siemens S7 connection
        
        Args:
            ip_address: PLC IP address
            rack: Rack number (usually 0)
            slot: Slot number (CPU slot, usually 1)
        """
        self.ip_address = ip_address
        self.rack = rack
        self.slot = slot
        self.client = snap7.client.Client()
        self.connected = False
        
    def connect(self) -> bool:
        """Establish connection to S7 PLC"""
        try:
            self.client.connect(self.ip_address, self.rack, self.slot)
            self.connected = True
            print(f"✓ Connected to Siemens S7 PLC at {self.ip_address}")
            
            # Get CPU info
            cpu_info = self.client.get_cpu_info()
            print(f"  CPU: {cpu_info.ModuleTypeName.decode('utf-8')}")
            print(f"  Serial: {cpu_info.SerialNumber.decode('utf-8')}")
            
            return True
        except Exception as e:
            print(f"✗ Failed to connect to S7 PLC: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Disconnect from PLC"""
        if self.connected:
            self.client.disconnect()
            self.connected = False
            print("Disconnected from S7 PLC")
    
    def read_db(self, db_number: int, start: int, size: int) -> bytearray:
        """
        Read data block from PLC
        
        Args:
            db_number: Data block number (e.g., DB1, DB10)
            start: Start byte address
            size: Number of bytes to read
        
        Returns:
            bytearray of data
        """
        try:
            data = self.client.db_read(db_number, start, size)
            return data
        except Exception as e:
            print(f"Error reading DB{db_number}: {e}")
            return bytearray()
    
    def write_db(self, db_number: int, start: int, data: bytearray) -> bool:
        """
        Write data to data block
        
        Args:
            db_number: Data block number
            start: Start byte address
            data: Data to write
        """
        try:
            self.client.db_write(db_number, start, data)
            return True
        except Exception as e:
            print(f"Error writing to DB{db_number}: {e}")
            return False
    
    def read_real(self, db_number: int, byte_offset: int) -> float:
        """Read REAL (32-bit float) from DB"""
        data = self.read_db(db_number, byte_offset, 4)
        if data:
            return snap7.util.get_real(data, 0)
        return 0.0
    
    def write_real(self, db_number: int, byte_offset: int, value: float) -> bool:
        """Write REAL (32-bit float) to DB"""
        data = bytearray(4)
        snap7.util.set_real(data, 0, value)
        return self.write_db(db_number, byte_offset, data)
    
    def read_int(self, db_number: int, byte_offset: int) -> int:
        """Read INT (16-bit signed integer) from DB"""
        data = self.read_db(db_number, byte_offset, 2)
        if data:
            return snap7.util.get_int(data, 0)
        return 0
    
    def write_int(self, db_number: int, byte_offset: int, value: int) -> bool:
        """Write INT (16-bit signed integer) to DB"""
        data = bytearray(2)
        snap7.util.set_int(data, 0, value)
        return self.write_db(db_number, byte_offset, data)
    
    def read_dint(self, db_number: int, byte_offset: int) -> int:
        """Read DINT (32-bit signed integer) from DB"""
        data = self.read_db(db_number, byte_offset, 4)
        if data:
            return snap7.util.get_dint(data, 0)
        return 0
    
    def write_dint(self, db_number: int, byte_offset: int, value: int) -> bool:
        """Write DINT (32-bit signed integer) to DB"""
        data = bytearray(4)
        snap7.util.set_dint(data, 0, value)
        return self.write_db(db_number, byte_offset, data)
    
    def read_bool(self, db_number: int, byte_offset: int, bit_offset: int) -> bool:
        """Read BOOL from DB"""
        data = self.read_db(db_number, byte_offset, 1)
        if data:
            return snap7.util.get_bool(data, 0, bit_offset)
        return False
    
    def write_bool(self, db_number: int, byte_offset: int, bit_offset: int, value: bool) -> bool:
        """Write BOOL to DB"""
        data = self.read_db(db_number, byte_offset, 1)
        snap7.util.set_bool(data, 0, bit_offset, value)
        return self.write_db(db_number, byte_offset, data)
    
    def read_string(self, db_number: int, byte_offset: int, max_length: int = 254) -> str:
        """Read STRING from DB (S7 string format)"""
        data = self.read_db(db_number, byte_offset, max_length + 2)
        if data:
            return snap7.util.get_string(data, 0)
        return ""
    
    def write_string(self, db_number: int, byte_offset: int, value: str, max_length: int = 254) -> bool:
        """Write STRING to DB"""
        data = bytearray(max_length + 2)
        snap7.util.set_string(data, 0, value, max_length)
        return self.write_db(db_number, byte_offset, data)


# ------------------------------------------------------------------------------
# ALLEN-BRADLEY / ROCKWELL AUTOMATION INTEGRATION
# ------------------------------------------------------------------------------

class AllenBradleyClient:
    """
    Complete Allen-Bradley (Rockwell Automation) PLC integration
    
    Supported PLCs:
    - ControlLogix
    - CompactLogix
    - MicroLogix (limited)
    - Micro800
    """
    
    def __init__(self, ip_address: str, slot: int = 0):
        """
        Initialize Allen-Bradley connection
        
        Args:
            ip_address: PLC IP address
            slot: Processor slot (usually 0)
        """
        self.ip_address = ip_address
        self.slot = slot
        self.plc = None
        self.connected = False
    
    def connect(self) -> bool:
        """Establish connection to Allen-Bradley PLC"""
        try:
            self.plc = LogixDriver(self.ip_address, slot=self.slot)
            self.plc.open()
            
            if self.plc.connected:
                self.connected = True
                print(f"✓ Connected to Allen-Bradley PLC at {self.ip_address}")
                
                # Get PLC info
                info = self.plc.get_plc_info()
                print(f"  Name: {info.value['name']}")
                print(f"  Product: {info.value['product_name']}")
                print(f"  Revision: {info.value['revision']}")
                
                return True
            else:
                print("✗ Failed to connect to Allen-Bradley PLC")
                return False
                
        except Exception as e:
            print(f"✗ Error connecting to Allen-Bradley PLC: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Disconnect from PLC"""
        if self.plc and self.connected:
            self.plc.close()
            self.connected = False
            print("Disconnected from Allen-Bradley PLC")
    
    def read_tag(self, tag_name: str) -> Any:
        """
        Read a tag value
        
        Args:
            tag_name: Tag name (e.g., "Program:MainProgram.Temperature")
        
        Returns:
            Tag value or None
        """
        try:
            result = self.plc.read(tag_name)
            if result.error:
                print(f"Error reading {tag_name}: {result.error}")
                return None
            return result.value
        except Exception as e:
            print(f"Exception reading {tag_name}: {e}")
            return None
    
    def write_tag(self, tag_name: str, value: Any) -> bool:
        """
        Write a tag value
        
        Args:
            tag_name: Tag name
            value: Value to write
        """
        try:
            result = self.plc.write((tag_name, value))
            if result.error:
                print(f"Error writing {tag_name}: {result.error}")
                return False
            return True
        except Exception as e:
            print(f"Exception writing {tag_name}: {e}")
            return False
    
    def read_multiple_tags(self, tag_names: List[str]) -> Dict[str, Any]:
        """Read multiple tags in one request"""
        try:
            results = self.plc.read(*tag_names)
            tag_values = {}
            
            for tag_name, result in zip(tag_names, results):
                if not result.error:
                    tag_values[tag_name] = result.value
                else:
                    print(f"Error reading {tag_name}: {result.error}")
                    tag_values[tag_name] = None
            
            return tag_values
        except Exception as e:
            print(f"Exception reading multiple tags: {e}")
            return {}
    
    def write_multiple_tags(self, tag_values: Dict[str, Any]) -> bool:
        """Write multiple tags in one request"""
        try:
            write_data = [(tag, value) for tag, value in tag_values.items()]
            results = self.plc.write(*write_data)
            
            success = True
            for tag, result in zip(tag_values.keys(), results):
                if result.error:
                    print(f"Error writing {tag}: {result.error}")
                    success = False
            
            return success
        except Exception as e:
            print(f"Exception writing multiple tags: {e}")
            return False
    
    def get_tag_list(self, program: str = None) -> List[Dict]:
        """
        Get list of all tags in PLC or specific program
        
        Args:
            program: Program name (None for controller-scoped tags)
        """
        try:
            tags = self.plc.get_tag_list(program=program)
            return tags.value if tags.value else []
        except Exception as e:
            print(f"Error getting tag list: {e}")
            return []


# ------------------------------------------------------------------------------
# MODBUS TCP INTEGRATION
# ------------------------------------------------------------------------------

class ModbusTCPClient:
    """
    Complete Modbus TCP integration
    
    Supports most Modbus-capable devices:
    - Industrial PLCs
    - VFDs (Variable Frequency Drives)
    - Temperature controllers
    - Power meters
    """
    
    def __init__(self, ip_address: str, port: int = 502, unit_id: int = 1):
        """
        Initialize Modbus TCP connection
        
        Args:
            ip_address: Device IP address
            port: Modbus TCP port (default 502)
            unit_id: Modbus unit ID (default 1)
        """
        self.ip_address = ip_address
        self.port = port
        self.unit_id = unit_id
        self.client = ModbusTcpClient(ip_address, port=port)
        self.connected = False
    
    def connect(self) -> bool:
        """Establish connection to Modbus device"""
        try:
            self.connected = self.client.connect()
            if self.connected:
                print(f"✓ Connected to Modbus TCP device at {self.ip_address}:{self.port}")
                return True
            else:
                print("✗ Failed to connect to Modbus TCP device")
                return False
        except Exception as e:
            print(f"✗ Error connecting to Modbus device: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Disconnect from Modbus device"""
        if self.connected:
            self.client.close()
            self.connected = False
            print("Disconnected from Modbus device")
    
    # Coils (Digital Outputs) - Function Code 01, 05, 15
    
    def read_coils(self, address: int, count: int = 1) -> List[bool]:
        """Read coil(s) - Digital output status"""
        try:
            result = self.client.read_coils(address, count, unit=self.unit_id)
            if not result.isError():
                return result.bits[:count]
            else:
                print(f"Error reading coils at {address}: {result}")
                return []
        except Exception as e:
            print(f"Exception reading coils: {e}")
            return []
    
    def write_coil(self, address: int, value: bool) -> bool:
        """Write single coil - Digital output"""
        try:
            result = self.client.write_coil(address, value, unit=self.unit_id)
            return not result.isError()
        except Exception as e:
            print(f"Exception writing coil: {e}")
            return False
    
    def write_coils(self, address: int, values: List[bool]) -> bool:
        """Write multiple coils"""
        try:
            result = self.client.write_coils(address, values, unit=self.unit_id)
            return not result.isError()
        except Exception as e:
            print(f"Exception writing coils: {e}")
            return False
    
    # Discrete Inputs (Digital Inputs) - Function Code 02
    
    def read_discrete_inputs(self, address: int, count: int = 1) -> List[bool]:
        """Read discrete input(s) - Digital input status"""
        try:
            result = self.client.read_discrete_inputs(address, count, unit=self.unit_id)
            if not result.isError():
                return result.bits[:count]
            else:
                print(f"Error reading discrete inputs at {address}: {result}")
                return []
        except Exception as e:
            print(f"Exception reading discrete inputs: {e}")
            return []
    
    # Holding Registers (Read/Write) - Function Code 03, 06, 16
    
    def read_holding_registers(self, address: int, count: int = 1) -> List[int]:
        """Read holding register(s) - Read/write registers"""
        try:
            result = self.client.read_holding_registers(address, count, unit=self.unit_id)
            if not result.isError():
                return result.registers
            else:
                print(f"Error reading holding registers at {address}: {result}")
                return []
        except Exception as e:
            print(f"Exception reading holding registers: {e}")
            return []
    
    def write_register(self, address: int, value: int) -> bool:
        """Write single holding register"""
        try:
            result = self.client.write_register(address, value, unit=self.unit_id)
            return not result.isError()
        except Exception as e:
            print(f"Exception writing register: {e}")
            return False
    
    def write_registers(self, address: int, values: List[int]) -> bool:
        """Write multiple holding registers"""
        try:
            result = self.client.write_registers(address, values, unit=self.unit_id)
            return not result.isError()
        except Exception as e:
            print(f"Exception writing registers: {e}")
            return False
    
    # Input Registers (Read-only) - Function Code 04
    
    def read_input_registers(self, address: int, count: int = 1) -> List[int]:
        """Read input register(s) - Read-only registers"""
        try:
            result = self.client.read_input_registers(address, count, unit=self.unit_id)
            if not result.isError():
                return result.registers
            else:
                print(f"Error reading input registers at {address}: {result}")
                return []
        except Exception as e:
            print(f"Exception reading input registers: {e}")
            return []
    
    # Data type conversions
    
    def read_float32(self, address: int, byte_order: str = 'big') -> float:
        """
        Read 32-bit float from two consecutive registers
        
        Args:
            address: Starting register address
            byte_order: 'big' or 'little' endian
        """
        registers = self.read_holding_registers(address, 2)
        if len(registers) == 2:
            if byte_order == 'big':
                value = (registers[0] << 16) | registers[1]
            else:
                value = (registers[1] << 16) | registers[0]
            return struct.unpack('!f', struct.pack('!I', value))[0]
        return 0.0
    
    def write_float32(self, address: int, value: float, byte_order: str = 'big') -> bool:
        """Write 32-bit float to two consecutive registers"""
        int_value = struct.unpack('!I', struct.pack('!f', value))[0]
        if byte_order == 'big':
            registers = [(int_value >> 16) & 0xFFFF, int_value & 0xFFFF]
        else:
            registers = [int_value & 0xFFFF, (int_value >> 16) & 0xFFFF]
        return self.write_registers(address, registers)
    
    def read_int32(self, address: int, byte_order: str = 'big') -> int:
        """Read 32-bit signed integer from two consecutive registers"""
        registers = self.read_holding_registers(address, 2)
        if len(registers) == 2:
            if byte_order == 'big':
                value = (registers[0] << 16) | registers[1]
            else:
                value = (registers[1] << 16) | registers[0]
            # Convert unsigned to signed
            if value >= 2**31:
                value -= 2**32
            return value
        return 0
    
    def write_int32(self, address: int, value: int, byte_order: str = 'big') -> bool:
        """Write 32-bit signed integer to two consecutive registers"""
        # Convert signed to unsigned
        if value < 0:
            value += 2**32
        
        if byte_order == 'big':
            registers = [(value >> 16) & 0xFFFF, value & 0xFFFF]
        else:
            registers = [value & 0xFFFF, (value >> 16) & 0xFFFF]
        return self.write_registers(address, registers)


# ------------------------------------------------------------------------------
# OPC UA INTEGRATION
# ------------------------------------------------------------------------------

class OPCUAClientWrapper:
    """
    Complete OPC UA integration
    
    Works with any OPC UA server including:
    - Siemens S7 with OPC UA
    - Allen-Bradley with FactoryTalk
    - KEPServerEX
    - Ignition OPC UA
    """
    
    def __init__(self, endpoint_url: str, username: str = None, password: str = None):
        """
        Initialize OPC UA connection
        
        Args:
            endpoint_url: OPC UA endpoint (e.g., "opc.tcp://192.168.1.10:4840")
            username: Optional username for authentication
            password: Optional password for authentication
        """
        self.endpoint_url = endpoint_url
        self.username = username
        self.password = password
        self.client = None
        self.connected = False
        self.subscriptions = []
    
    def connect(self) -> bool:
        """Establish connection to OPC UA server"""
        try:
            self.client = OPCUAClient(self.endpoint_url)
            
            # Set authentication if provided
            if self.username and self.password:
                self.client.set_user(self.username)
                self.client.set_password(self.password)
            
            self.client.connect()
            self.connected = True
            
            print(f"✓ Connected to OPC UA server at {self.endpoint_url}")
            
            # Get server info
            server_info = self.client.get_server_node().get_browse_name()
            print(f"  Server: {server_info}")
            
            return True
            
        except Exception as e:
            print(f"✗ Error connecting to OPC UA server: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Disconnect from OPC UA server"""
        if self.client and self.connected:
            # Unsubscribe from all subscriptions
            for sub in self.subscriptions:
                try:
                    sub.delete()
                except:
                    pass
            
            self.client.disconnect()
            self.connected = False
            print("Disconnected from OPC UA server")
    
    def read_node(self, node_id: str) -> Any:
        """
        Read node value
        
        Args:
            node_id: Node ID (e.g., "ns=2;s=Device1.Temperature")
        """
        try:
            node = self.client.get_node(node_id)
            value = node.get_value()
            return value
        except Exception as e:
            print(f"Error reading node {node_id}: {e}")
            return None
    
    def write_node(self, node_id: str, value: Any, data_type: str = None) -> bool:
        """
        Write node value
        
        Args:
            node_id: Node ID
            value: Value to write
            data_type: Optional OPC UA data type
        """
        try:
            node = self.client.get_node(node_id)
            
            # Convert to OPC UA variant if data type specified
            if data_type:
                variant_type = getattr(ua.VariantType, data_type)
                variant = ua.Variant(value, variant_type)
                node.set_value(ua.DataValue(variant))
            else:
                node.set_value(value)
            
            return True
        except Exception as e:
            print(f"Error writing node {node_id}: {e}")
            return False
    
    def browse_nodes(self, parent_node_id: str = "i=85") -> List[Dict]:
        """
        Browse child nodes
        
        Args:
            parent_node_id: Parent node ID (default: Objects folder)
        
        Returns:
            List of node information dictionaries
        """
        try:
            parent = self.client.get_node(parent_node_id)
            children = parent.get_children()
            
            node_list = []
            for child in children:
                node_info = {
                    'node_id': child.nodeid.to_string(),
                    'browse_name': child.get_browse_name().Name,
                    'display_name': child.get_display_name().Text,
                    'node_class': child.get_node_class().name
                }
                node_list.append(node_info)
            
            return node_list
        except Exception as e:
            print(f"Error browsing nodes: {e}")
            return []
    
    def subscribe_to_node(self, node_id: str, callback_func, interval: int = 100):
        """
        Subscribe to node value changes
        
        Args:
            node_id: Node ID to monitor
            callback_func: Function to call when value changes
            interval: Publishing interval in milliseconds
        """
        try:
            # Create subscription
            handler = OPCUASubscriptionHandler(callback_func)
            subscription = self.client.create_subscription(interval, handler)
            
            # Subscribe to node
            node = self.client.get_node(node_id)
            handle = subscription.subscribe_data_change(node)
            
            self.subscriptions.append(subscription)
            print(f"Subscribed to {node_id}")
            
            return subscription
        except Exception as e:
            print(f"Error subscribing to node {node_id}: {e}")
            return None


class OPCUASubscriptionHandler:
    """Handler for OPC UA subscription callbacks"""
    
    def __init__(self, callback_func):
        self.callback_func = callback_func
    
    def datachange_notification(self, node, val, data):
        """Called when subscribed node value changes"""
        try:
            self.callback_func(node, val, data)
        except Exception as e:
            print(f"Error in subscription callback: {e}")


# ==============================================================================
# SECTION 2: MTP INTEGRATION LAYER
# ==============================================================================

class MTPPLCBridge:
    """
    Bridge between MTP modules and PLC systems
    Maps MTP process values to PLC addresses
    """
    
    def __init__(self, plc_client, mapping_config: Dict):
        """
        Initialize MTP-PLC bridge
        
        Args:
            plc_client: PLC client instance (any of the above)
            mapping_config: Dictionary mapping MTP tags to PLC addresses
        """
        self.plc = plc_client
        self.mapping = mapping_config
        self.read_cache = {}
        self.write_queue = queue.Queue()
        self.running = False
        self.poll_thread = None
        self.write_thread = None
    
    def start(self, poll_interval: float = 0.1):
        """Start cyclic read/write operations"""
        self.running = True
        
        # Start polling thread
        self.poll_thread = threading.Thread(target=self._poll_loop, args=(poll_interval,))
        self.poll_thread.daemon = True
        self.poll_thread.start()
        
        # Start write thread
        self.write_thread = threading.Thread(target=self._write_loop)
        self.write_thread.daemon = True
        self.write_thread.start()
        
        print("MTP-PLC Bridge started")
    
    def stop(self):
        """Stop all operations"""
        self.running = False
        if self.poll_thread:
            self.poll_thread.join(timeout=2)
        if self.write_thread:
            self.write_thread.join(timeout=2)
        print("MTP-PLC Bridge stopped")
    
    def _poll_loop(self, interval: float):
        """Continuous polling of PLC tags"""
        while self.running:
            try:
                for mtp_tag, plc_config in self.mapping.items():
                    if plc_config.get('direction') in ['read', 'bidirectional']:
                        value = self._read_plc_value(plc_config)
                        if value is not None:
                            self.read_cache[mtp_tag] = {
                                'value': value,
                                'timestamp': datetime.now(),
                                'quality': 'GOOD'
                            }
                
                time.sleep(interval)
            except Exception as e:
                print(f"Error in poll loop: {e}")
    
    def _write_loop(self):
        """Process write queue"""
        while self.running:
            try:
                # Get write request from queue (with timeout)
                try:
                    write_request = self.write_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                
                mtp_tag = write_request['tag']
                value = write_request['value']
                
                if mtp_tag in self.mapping:
                    plc_config = self.mapping[mtp_tag]
                    if plc_config.get('direction') in ['write', 'bidirectional']:
                        self._write_plc_value(plc_config, value)
                
                self.write_queue.task_done()
            except Exception as e:
                print(f"Error in write loop: {e}")
    
    def _read_plc_value(self, plc_config: Dict) -> Any:
        """Read value from PLC based on configuration"""
        plc_type = plc_config.get('plc_type')
        address = plc_config.get('address')
        data_type = plc_config.get('data_type')
        
        try:
            if plc_type == PLCType.SIEMENS_S7.value:
                # Parse S7 address (e.g., "DB10.DBD4")
                parts = address.split('.')
                db_num = int(parts[0].replace('DB', ''))
                
                if 'DBX' in parts[1]:  # BOOL
                    byte_offset = int(parts[1].replace('DBX', ''))
                    bit_offset = int(parts[2]) if len(parts) > 2 else 0
                    return self.plc.read_bool(db_num, byte_offset, bit_offset)
                elif 'DBW' in parts[1]:  # INT
                    byte_offset = int(parts[1].replace('DBW', ''))
                    return self.plc.read_int(db_num, byte_offset)
                elif 'DBD' in parts[1]:  # DINT or REAL
                    byte_offset = int(parts[1].replace('DBD', ''))
                    if data_type == 'REAL':
                        return self.plc.read_real(db_num, byte_offset)
                    else:
                        return self.plc.read_dint(db_num, byte_offset)
            
            elif plc_type == PLCType.ALLEN_BRADLEY.value:
                return self.plc.read_tag(address)
            
            elif plc_type == PLCType.MODBUS_TCP.value:
                addr = int(address)
                if data_type == 'BOOL':
                    values = self.plc.read_coils(addr, 1)
                    return values[0] if values else False
                elif data_type == 'REAL':
                    return self.plc.read_float32(addr)
                elif data_type == 'INT':
                    values = self.plc.read_holding_registers(addr, 1)
                    return values[0] if values else 0
                elif data_type == 'DINT':
                    return self.plc.read_int32(addr)
            
            elif plc_type == PLCType.OPCUA.value:
                return self.plc.read_node(address)
        
        except Exception as e:
            print(f"Error reading {address}: {e}")
            return None
    
    def _write_plc_value(self, plc_config: Dict, value: Any) -> bool:
        """Write value to PLC based on configuration"""
        plc_type = plc_config.get('plc_type')
        address = plc_config.get('address')
        data_type = plc_config.get('data_type')
        
        try:
            if plc_type == PLCType.SIEMENS_S7.value:
                parts = address.split('.')
                db_num = int(parts[0].replace('DB', ''))
                
                if 'DBX' in parts[1]:  # BOOL
                    byte_offset = int(parts[1].replace('DBX', ''))
                    bit_offset = int(parts[2]) if len(parts) > 2 else 0
                    return self.plc.write_bool(db_num, byte_offset, bit_offset, value)
                elif 'DBW' in parts[1]:  # INT
                    byte_offset = int(parts[1].replace('DBW', ''))
                    return self.plc.write_int(db_num, byte_offset, value)
                elif 'DBD' in parts[1]:  # DINT or REAL
                    byte_offset = int(parts[1].replace('DBD', ''))
                    if data_type == 'REAL':
                        return self.plc.write_real(db_num, byte_offset, value)
                    else:
                        return self.plc.write_dint(db_num, byte_offset, value)
            
            elif plc_type == PLCType.ALLEN_BRADLEY.value:
                return self.plc.write_tag(address, value)
            
            elif plc_type == PLCType.MODBUS_TCP.value:
                addr = int(address)
                if data_type == 'BOOL':
                    return self.plc.write_coil(addr, value)
                elif data_type == 'REAL':
                    return self.plc.write_float32(addr, value)
                elif data_type == 'INT':
                    return self.plc.write_register(addr, value)
                elif data_type == 'DINT':
                    return self.plc.write_int32(addr, value)
            
            elif plc_type == PLCType.OPCUA.value:
                return self.plc.write_node(address, value)
        
        except Exception as e:
            print(f"Error writing {address}: {e}")
            return False
    
    def read_mtp_tag(self, tag_name: str) -> Optional[Dict]:
        """Read cached value for MTP tag"""
        return self.read_cache.get(tag_name)
    
    def write_mtp_tag(self, tag_name: str, value: Any):
        """Queue write operation for MTP tag"""
        self.write_queue.put({'tag': tag_name, 'value': value})
    
    def get_all_values(self) -> Dict:
        """Get all cached values"""
        return self.read_cache.copy()


# ==============================================================================
# SECTION 3: COMPLETE INTEGRATION EXAMPLES
# ==============================================================================

def example_siemens_s7_mtp_integration():
    """
    Complete example: Siemens S7-1500 with MTP heater control
    """
    print("\n" + "="*80)
    print("EXAMPLE 1: Siemens S7-1500 MTP Integration")
    print("="*80)
    
    # Define mapping configuration
    mapping_config = {
        # MTP Tag -> PLC Address
        'HeaterPEA.Temperature.V': {
            'plc_type': 'siemens_s7',
            'address': 'DB10.DBD0',  # DB10, Double Word at byte 0
            'data_type': 'REAL',
            'direction': 'read',
            'scaling': 1.0,
            'unit': '°C'
        },
        'HeaterPEA.Setpoint.V': {
            'plc_type': 'siemens_s7',
            'address': 'DB10.DBD4',  # DB10, Double Word at byte 4
            'data_type': 'REAL',
            'direction': 'bidirectional',
            'scaling': 1.0,
            'unit': '°C'
        },
        'HeaterPEA.Enable.V': {
            'plc_type': 'siemens_s7',
            'address': 'DB10.DBX8.0',  # DB10, Byte 8, Bit 0
            'data_type': 'BOOL',
            'direction': 'write',
        },
        'HeaterPEA.Running.V': {
            'plc_type': 'siemens_s7',
            'address': 'DB10.DBX9.0',  # DB10, Byte 9, Bit 0
            'data_type': 'BOOL',
            'direction': 'read',
        },
        'HeaterPEA.PowerOutput.V': {
            'plc_type': 'siemens_s7',
            'address': 'DB10.DBD12',  # DB10, Double Word at byte 12
            'data_type': 'REAL',
            'direction': 'read',
            'scaling': 1.0,
            'unit': '%'
        }
    }
    
    # Connect to S7 PLC
    s7_client = SiemensS7Client(
        ip_address="192.168.1.10",
        rack=0,
        slot=1
    )
    
    if not s7_client.connect():
        return
    
    # Create MTP bridge
    bridge = MTPPLCBridge(s7_client, mapping_config)
    bridge.start(poll_interval=0.1)  # Poll every 100ms
    
    try:
        # Simulate MTP operation
        print("\nStarting MTP heater control...")
        
        # Set setpoint
        print("Setting temperature setpoint to 75.0°C")
        bridge.write_mtp_tag('HeaterPEA.Setpoint.V', 75.0)
        time.sleep(0.5)
        
        # Enable heater
        print("Enabling heater")
        bridge.write_mtp_tag('HeaterPEA.Enable.V', True)
        
        # Monitor for 10 seconds
        print("\nMonitoring process values:")
        for i in range(20):
            values = bridge.get_all_values()
            
            temp = values.get('HeaterPEA.Temperature.V', {}).get('value', 0)
            setpoint = values.get('HeaterPEA.Setpoint.V', {}).get('value', 0)
            running = values.get('HeaterPEA.Running.V', {}).get('value', False)
            power = values.get('HeaterPEA.PowerOutput.V', {}).get('value', 0)
            
            print(f"[{i*0.5:.1f}s] Temp: {temp:.1f}°C | SP: {setpoint:.1f}°C | "
                  f"Running: {running} | Power: {power:.1f}%")
            
            time.sleep(0.5)
        
        # Disable heater
        print("\nDisabling heater")
        bridge.write_mtp_tag('HeaterPEA.Enable.V', False)
        time.sleep(1)
        
    finally:
        bridge.stop()
        s7_client.disconnect()


def example_allen_bradley_mtp_integration():
    """
    Complete example: Allen-Bradley ControlLogix with MTP mixer control
    """
    print("\n" + "="*80)
    print("EXAMPLE 2: Allen-Bradley ControlLogix MTP Integration")
    print("="*80)
    
    # Define mapping configuration
    mapping_config = {
        'MixerPEA.Speed.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerSpeed',
            'data_type': 'REAL',
            'direction': 'bidirectional',
            'unit': 'RPM'
        },
        'MixerPEA.CurrentSpeed.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerCurrentSpeed',
            'data_type': 'REAL',
            'direction': 'read',
            'unit': 'RPM'
        },
        'MixerPEA.Start.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerStart',
            'data_type': 'BOOL',
            'direction': 'write',
        },
        'MixerPEA.Stop.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerStop',
            'data_type': 'BOOL',
            'direction': 'write',
        },
        'MixerPEA.Running.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerRunning',
            'data_type': 'BOOL',
            'direction': 'read',
        },
        'MixerPEA.Torque.V': {
            'plc_type': 'allen_bradley',
            'address': 'Program:MainProgram.MixerTorque',
            'data_type': 'REAL',
            'direction': 'read',
            'unit': 'Nm'
        }
    }
    
    # Connect to Allen-Bradley PLC
    ab_client = AllenBradleyClient(
        ip_address="192.168.1.20",
        slot=0
    )
    
    if not ab_client.connect():
        return
    
    # Create MTP bridge
    bridge = MTPPLCBridge(ab_client, mapping_config)
    bridge.start(poll_interval=0.1)
    
    try:
        print("\nStarting MTP mixer control...")
        
        # Set speed setpoint
        print("Setting mixer speed to 1500 RPM")
        bridge.write_mtp_tag('MixerPEA.Speed.V', 1500.0)
        time.sleep(0.5)
        
        # Start mixer
        print("Starting mixer")
        bridge.write_mtp_tag('MixerPEA.Start.V', True)
        time.sleep(0.1)
        bridge.write_mtp_tag('MixerPEA.Start.V', False)  # Edge trigger
        
        # Monitor
        print("\nMonitoring mixer operation:")
        for i in range(20):
            values = bridge.get_all_values()
            
            speed_sp = values.get('MixerPEA.Speed.V', {}).get('value', 0)
            speed = values.get('MixerPEA.CurrentSpeed.V', {}).get('value', 0)
            running = values.get('MixerPEA.Running.V', {}).get('value', False)
            torque = values.get('MixerPEA.Torque.V', {}).get('value', 0)
            
            print(f"[{i*0.5:.1f}s] Speed: {speed:.0f}/{speed_sp:.0f} RPM | "
                  f"Running: {running} | Torque: {torque:.1f} Nm")
            
            time.sleep(0.5)
        
        # Stop mixer
        print("\nStopping mixer")
        bridge.write_mtp_tag('MixerPEA.Stop.V', True)
        time.sleep(0.1)
        bridge.write_mtp_tag('MixerPEA.Stop.V', False)
        time.sleep(1)
        
    finally:
        bridge.stop()
        ab_client.disconnect()


def example_modbus_mtp_integration():
    """
    Complete example: Modbus TCP device with MTP valve control
    """
    print("\n" + "="*80)
    print("EXAMPLE 3: Modbus TCP MTP Integration")
    print("="*80)
    
    # Define mapping configuration
    mapping_config = {
        'ValvePEA.Position.V': {
            'plc_type': 'modbus_tcp',
            'address': '0',  # Holding register 0
            'data_type': 'REAL',
            'direction': 'bidirectional',
            'unit': '%'
        },
        'ValvePEA.ActualPosition.V': {
            'plc_type': 'modbus_tcp',
            'address': '2',  # Holding register 2
            'data_type': 'REAL',
            'direction': 'read',
            'unit': '%'
        },
        'ValvePEA.Open.V': {
            'plc_type': 'modbus_tcp',
            'address': '0',  # Coil 0
            'data_type': 'BOOL',
            'direction': 'write',
        },
        'ValvePEA.Close.V': {
            'plc_type': 'modbus_tcp',
            'address': '1',  # Coil 1
            'data_type': 'BOOL',
            'direction': 'write',
        },
        'ValvePEA.IsOpen.V': {
            'plc_type': 'modbus_tcp',
            'address': '10',  # Discrete input 10
            'data_type': 'BOOL',
            'direction': 'read',
        },
        'ValvePEA.IsClosed.V': {
            'plc_type': 'modbus_tcp',
            'address': '11',  # Discrete input 11
            'data_type': 'BOOL',
            'direction': 'read',
        }
    }
    
    # Connect to Modbus device
    modbus_client = ModbusTCPClient(
        ip_address="192.168.1.30",
        port=502,
        unit_id=1
    )
    
    if not modbus_client.connect():
        return
    
    # Create MTP bridge
    bridge = MTPPLCBridge(modbus_client, mapping_config)
    bridge.start(poll_interval=0.1)
    
    try:
        print("\nStarting MTP valve control...")
        
        # Open valve to 75%
        print("Opening valve to 75%")
        bridge.write_mtp_tag('ValvePEA.Position.V', 75.0)
        
        # Monitor
        print("\nMonitoring valve position:")
        for i in range(20):
            values = bridge.get_all_values()
            
            position_sp = values.get('ValvePEA.Position.V', {}).get('value', 0)
            position = values.get('ValvePEA.ActualPosition.V', {}).get('value', 0)
            is_open = values.get('ValvePEA.IsOpen.V', {}).get('value', False)
            is_closed = values.get('ValvePEA.IsClosed.V', {}).get('value', False)
            
            status = "OPEN" if is_open else ("CLOSED" if is_closed else "MOVING")
            
            print(f"[{i*0.5:.1f}s] Position: {position:.1f}/{position_sp:.1f}% | "
                  f"Status: {status}")
            
            time.sleep(0.5)
        
        # Close valve
        print("\nClosing valve")
        bridge.write_mtp_tag('ValvePEA.Position.V', 0.0)
        time.sleep(2)
        
    finally:
        bridge.stop()
        modbus_client.disconnect()


def example_opcua_mtp_integration():
    """
    Complete example: OPC UA with MTP pump control
    """
    print("\n" + "="*80)
    print("EXAMPLE 4: OPC UA MTP Integration")
    print("="*80)
    
    # Define mapping configuration
    mapping_config = {
        'PumpPEA.FlowRate.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.FlowRate',
            'data_type': 'Float',
            'direction': 'bidirectional',
            'unit': 'L/min'
        },
        'PumpPEA.ActualFlow.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.ActualFlow',
            'data_type': 'Float',
            'direction': 'read',
            'unit': 'L/min'
        },
        'PumpPEA.Start.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.Start',
            'data_type': 'Boolean',
            'direction': 'write',
        },
        'PumpPEA.Stop.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.Stop',
            'data_type': 'Boolean',
            'direction': 'write',
        },
        'PumpPEA.Running.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.Running',
            'data_type': 'Boolean',
            'direction': 'read',
        },
        'PumpPEA.Pressure.V': {
            'plc_type': 'opcua',
            'address': 'ns=2;s=PumpSystem.Pressure',
            'data_type': 'Float',
            'direction': 'read',
            'unit': 'bar'
        }
    }
    
    # Connect to OPC UA server
    opcua_client = OPCUAClientWrapper(
        endpoint_url="opc.tcp://192.168.1.40:4840",
        username="admin",
        password="password"
    )
    
    if not opcua_client.connect():
        return
    
    # Create MTP bridge
    bridge = MTPPLCBridge(opcua_client, mapping_config)
    bridge.start(poll_interval=0.1)
    
    try:
        print("\nStarting MTP pump control...")
        
        # Set flow rate
        print("Setting flow rate to 50 L/min")
        bridge.write_mtp_tag('PumpPEA.FlowRate.V', 50.0)
        time.sleep(0.5)
        
        # Start pump
        print("Starting pump")
        bridge.write_mtp_tag('PumpPEA.Start.V', True)
        time.sleep(0.1)
        bridge.write_mtp_tag('PumpPEA.Start.V', False)
        
        # Monitor
        print("\nMonitoring pump operation:")
        for i in range(20):
            values = bridge.get_all_values()
            
            flow_sp = values.get('PumpPEA.FlowRate.V', {}).get('value', 0)
            flow = values.get('PumpPEA.ActualFlow.V', {}).get('value', 0)
            running = values.get('PumpPEA.Running.V', {}).get('value', False)
            pressure = values.get('PumpPEA.Pressure.V', {}).get('value', 0)
            
            print(f"[{i*0.5:.1f}s] Flow: {flow:.1f}/{flow_sp:.1f} L/min | "
                  f"Running: {running} | Pressure: {pressure:.2f} bar")
            
            time.sleep(0.5)
        
        # Stop pump
        print("\nStopping pump")
        bridge.write_mtp_tag('PumpPEA.Stop.V', True)
        time.sleep(0.1)
        bridge.write_mtp_tag('PumpPEA.Stop.V', False)
        time.sleep(1)
        
    finally:
        bridge.stop()
        opcua_client.disconnect()


# ==============================================================================
# SECTION 4: CONFIGURATION UTILITIES
# ==============================================================================

def generate_mapping_from_json(json_file: str) -> Dict:
    """Load mapping configuration from JSON file"""
    try:
        with open(json_file, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading configuration: {e}")
        return {}


def save_mapping_to_json(mapping: Dict, json_file: str):
    """Save mapping configuration to JSON file"""
    try:
        with open(json_file, 'w') as f:
            json.dump(mapping, f, indent=2)
        print(f"Configuration saved to {json_file}")
    except Exception as e:
        print(f"Error saving configuration: {e}")


def create_example_mapping_json():
    """Create example mapping configuration file"""
    example_config = {
        "plc_connection": {
            "type": "siemens_s7",
            "ip_address": "192.168.1.10",
            "rack": 0,
            "slot": 1
        },
        "mapping": {
            "HeaterPEA.Temperature.V": {
                "plc_type": "siemens_s7",
                "address": "DB10.DBD0",
                "data_type": "REAL",
                "direction": "read",
                "scaling": 1.0,
                "unit": "°C",
                "description": "Process temperature"
            },
            "HeaterPEA.Setpoint.V": {
                "plc_type": "siemens_s7",
                "address": "DB10.DBD4",
                "data_type": "REAL",
                "direction": "bidirectional",
                "scaling": 1.0,
                "unit": "°C",
                "description": "Temperature setpoint"
            }
        }
    }
    
    save_mapping_to_json(example_config, "mtp_plc_mapping.json")
    print("\nExample configuration created: mtp_plc_mapping.json")


# ==============================================================================
# MAIN EXECUTION
# ==============================================================================

if __name__ == "__main__":
    print("="*80)
    print("MTP PLC INTEGRATION EXAMPLES")
    print("Complete integration examples for all major PLC brands")
    print("="*80)
    
    # Create example configuration file
    create_example_mapping_json()
    
    # Note: Uncomment the example you want to run
    # Make sure to update IP addresses and configurations!
    
    # example_siemens_s7_mtp_integration()
    # example_allen_bradley_mtp_integration()
    # example_modbus_mtp_integration()
    # example_opcua_mtp_integration()
    
    print("\n" + "="*80)
    print("SETUP INSTRUCTIONS:")
    print("="*80)
    print("""
1. Install required dependencies:
   pip install pymodbus opcua python-snap7 pycomm3

2. Update IP addresses and PLC addresses in the examples

3. Configure your PLC:
   - Enable communication protocol (S7, Ethernet/IP, Modbus, OPC UA)
   - Configure IP address and firewall rules
   - Create data blocks/tags according to mapping

4. Uncomment and run the example for your PLC type

5. Monitor the output for connection status and data exchange
    """)