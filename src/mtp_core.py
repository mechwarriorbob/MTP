"""
MTP (Module Type Package) Plugin for Ignition SCADA
===================================================

This module provides a framework for integrating Module Type Package (MTP)
functionality into Ignition SCADA systems. MTP enables standardized automation
module integration following ISA-88 and NAMUR standards.

Author: Auto-generated
Version: 1.0.0
Compatible with: Ignition 8.x
"""

import json
import time
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any


class OperationMode(Enum):
    """MTP Operation modes according to NAMUR NE150"""
    OFFLINE = 0
    OPERATOR = 1
    AUTOMATIC = 2
    MAINTENANCE = 3


class ServiceState(Enum):
    """Service execution states"""
    IDLE = 0
    STARTING = 1
    EXECUTE = 2
    COMPLETING = 3
    COMPLETED = 4
    PAUSING = 5
    PAUSED = 6
    RESUMING = 7
    HOLDING = 8
    HELD = 9
    UNHOLDING = 10
    STOPPING = 11
    STOPPED = 12
    ABORTING = 13
    ABORTED = 14
    RESETTING = 15


class ServiceCommand(Enum):
    """Service control commands"""
    START = "start"
    STOP = "stop"
    PAUSE = "pause"
    RESUME = "resume"
    ABORT = "abort"
    RESET = "reset"
    HOLD = "hold"
    UNHOLD = "unhold"


class ProcessValueIn:
    """Input process value with quality and timestamp"""
    
    def __init__(self, tag_path: str, value: Any = None):
        self.tag_path = tag_path
        self.value = value
        self.quality = "Good"
        self.timestamp = datetime.now()
    
    def read(self):
        """Read value from Ignition tag"""
        # In real implementation, use system.tag.readBlocking()
        print(f"Reading tag: {self.tag_path}")
        return self.value
    
    def __repr__(self):
        return f"PVI({self.tag_path}={self.value})"


class ProcessValueOut:
    """Output process value with interlock and protection"""
    
    def __init__(self, tag_path: str, default_value: Any = 0):
        self.tag_path = tag_path
        self.value = default_value
        self.interlock_active = False
        self.protection_active = False
    
    def write(self, value: Any):
        """Write value to Ignition tag with safety checks"""
        if self.interlock_active:
            print(f"Interlock active on {self.tag_path} - write blocked")
            return False
        
        if self.protection_active:
            print(f"Protection active on {self.tag_path} - write blocked")
            return False
        
        self.value = value
        # In real implementation, use system.tag.writeBlocking()
        print(f"Writing tag: {self.tag_path} = {value}")
        return True
    
    def __repr__(self):
        return f"PVO({self.tag_path}={self.value})"


class ServiceParameter:
    """Service parameter with min/max limits"""
    
    def __init__(self, name: str, value: Any, min_val: Any = None, max_val: Any = None):
        self.name = name
        self.value = value
        self.min_val = min_val
        self.max_val = max_val
    
    def set_value(self, value: Any) -> bool:
        """Set parameter value with validation"""
        if self.min_val is not None and value < self.min_val:
            print(f"Value {value} below minimum {self.min_val}")
            return False
        
        if self.max_val is not None and value > self.max_val:
            print(f"Value {value} above maximum {self.max_val}")
            return False
        
        self.value = value
        return True
    
    def __repr__(self):
        return f"Param({self.name}={self.value})"


class MTPService:
    """
    Base class for MTP Services
    Services represent procedural automation functions
    """
    
    def __init__(self, service_id: str, name: str):
        self.service_id = service_id
        self.name = name
        self.state = ServiceState.IDLE
        self.command = None
        self.parameters: Dict[str, ServiceParameter] = {}
        self.process_values_in: Dict[str, ProcessValueIn] = {}
        self.process_values_out: Dict[str, ProcessValueOut] = {}
        self.operation_mode = OperationMode.OFFLINE
        self.enabled = True
        
    def add_parameter(self, name: str, default: Any, min_val: Any = None, max_val: Any = None):
        """Add a service parameter"""
        self.parameters[name] = ServiceParameter(name, default, min_val, max_val)
    
    def add_process_value_in(self, name: str, tag_path: str):
        """Add input process value"""
        self.process_values_in[name] = ProcessValueIn(tag_path)
    
    def add_process_value_out(self, name: str, tag_path: str, default: Any = 0):
        """Add output process value"""
        self.process_values_out[name] = ProcessValueOut(tag_path, default)
    
    def execute_command(self, command: ServiceCommand) -> bool:
        """Execute service command with state validation"""
        print(f"Service {self.name}: Command {command.value} received (State: {self.state.name})")
        
        if not self.enabled:
            print(f"Service {self.name} is disabled")
            return False
        
        self.command = command
        
        # State transition logic
        if command == ServiceCommand.START and self.state == ServiceState.IDLE:
            self.state = ServiceState.STARTING
            return True
        elif command == ServiceCommand.STOP and self.state in [ServiceState.EXECUTE, ServiceState.PAUSED]:
            self.state = ServiceState.STOPPING
            return True
        elif command == ServiceCommand.PAUSE and self.state == ServiceState.EXECUTE:
            self.state = ServiceState.PAUSING
            return True
        elif command == ServiceCommand.RESUME and self.state == ServiceState.PAUSED:
            self.state = ServiceState.RESUMING
            return True
        elif command == ServiceCommand.ABORT:
            self.state = ServiceState.ABORTING
            return True
        elif command == ServiceCommand.RESET and self.state in [ServiceState.STOPPED, ServiceState.ABORTED, ServiceState.COMPLETED]:
            self.state = ServiceState.RESETTING
            return True
        else:
            print(f"Invalid command {command.value} for state {self.state.name}")
            return False
    
    def update(self):
        """Update service state machine - called cyclically"""
        # Read input process values
        for pvi in self.process_values_in.values():
            pvi.read()
        
        # State machine logic
        if self.state == ServiceState.STARTING:
            print(f"Service {self.name}: Starting...")
            self.state = ServiceState.EXECUTE
        
        elif self.state == ServiceState.EXECUTE:
            self._execute_logic()
        
        elif self.state == ServiceState.STOPPING:
            print(f"Service {self.name}: Stopping...")
            self.state = ServiceState.STOPPED
        
        elif self.state == ServiceState.ABORTING:
            print(f"Service {self.name}: Aborting...")
            self.state = ServiceState.ABORTED
        
        elif self.state == ServiceState.RESETTING:
            print(f"Service {self.name}: Resetting...")
            self.state = ServiceState.IDLE
    
    def _execute_logic(self):
        """Override this method with service-specific logic"""
        pass
    
    def to_dict(self) -> Dict:
        """Export service configuration to dictionary"""
        return {
            "service_id": self.service_id,
            "name": self.name,
            "state": self.state.name,
            "operation_mode": self.operation_mode.name,
            "enabled": self.enabled,
            "parameters": {k: v.value for k, v in self.parameters.items()},
            "process_values_in": {k: v.tag_path for k, v in self.process_values_in.items()},
            "process_values_out": {k: v.tag_path for k, v in self.process_values_out.items()}
        }


class DosageService(MTPService):
    """
    Example: Dosing service for material transfer
    """
    
    def __init__(self, service_id: str):
        super().__init__(service_id, "Dosage Service")
        
        # Add parameters
        self.add_parameter("target_amount", 100.0, 0.0, 1000.0)
        self.add_parameter("flow_rate", 10.0, 0.1, 50.0)
        self.add_parameter("tolerance", 2.0, 0.0, 10.0)
        
        # Add process values
        self.add_process_value_in("current_amount", "Process/Tank/Level")
        self.add_process_value_out("valve_position", "Process/Valve/Position", 0.0)
        
        self.accumulated_amount = 0.0
    
    def _execute_logic(self):
        """Dosing control logic"""
        target = self.parameters["target_amount"].value
        tolerance = self.parameters["tolerance"].value
        
        if self.accumulated_amount < target - tolerance:
            # Continue dosing
            flow_rate = self.parameters["flow_rate"].value
            self.process_values_out["valve_position"].write(flow_rate)
            self.accumulated_amount += 0.1  # Simulated increment
            print(f"Dosing: {self.accumulated_amount:.1f}/{target:.1f}")
        else:
            # Target reached
            self.process_values_out["valve_position"].write(0.0)
            self.state = ServiceState.COMPLETING
            print(f"Dosing complete: {self.accumulated_amount:.1f}")


class HeatingService(MTPService):
    """
    Example: Temperature control service
    """
    
    def __init__(self, service_id: str):
        super().__init__(service_id, "Heating Service")
        
        # Add parameters
        self.add_parameter("target_temperature", 80.0, 0.0, 200.0)
        self.add_parameter("ramp_rate", 2.0, 0.1, 10.0)
        
        # Add process values
        self.add_process_value_in("current_temperature", "Process/Temperature/PV")
        self.add_process_value_out("heater_power", "Process/Heater/Output", 0.0)
    
    def _execute_logic(self):
        """Temperature control logic"""
        current_temp = self.process_values_in["current_temperature"].value or 20.0
        target_temp = self.parameters["target_temperature"].value
        
        if current_temp < target_temp - 1.0:
            # Heat up
            power = min(100.0, (target_temp - current_temp) * 10)
            self.process_values_out["heater_power"].write(power)
            print(f"Heating: {current_temp:.1f}°C -> {target_temp:.1f}°C (Power: {power:.1f}%)")
        else:
            # Target reached
            self.process_values_out["heater_power"].write(0.0)
            self.state = ServiceState.COMPLETING
            print(f"Temperature reached: {current_temp:.1f}°C")


class MTPModule:
    """
    MTP Module container - represents a complete automation module
    """
    
    def __init__(self, module_id: str, name: str, version: str):
        self.module_id = module_id
        self.name = name
        self.version = version
        self.services: Dict[str, MTPService] = {}
        self.communication_active = False
        self.last_update = None
    
    def add_service(self, service: MTPService):
        """Add a service to the module"""
        self.services[service.service_id] = service
        print(f"Added service: {service.name} ({service.service_id})")
    
    def get_service(self, service_id: str) -> Optional[MTPService]:
        """Get service by ID"""
        return self.services.get(service_id)
    
    def update_all(self):
        """Update all services"""
        self.last_update = datetime.now()
        for service in self.services.values():
            service.update()
    
    def set_operation_mode(self, mode: OperationMode):
        """Set operation mode for all services"""
        print(f"Module {self.name}: Setting operation mode to {mode.name}")
        for service in self.services.values():
            service.operation_mode = mode
    
    def export_manifest(self) -> Dict:
        """Export MTP manifest (simplified)"""
        return {
            "module_id": self.module_id,
            "name": self.name,
            "version": self.version,
            "services": [service.to_dict() for service in self.services.values()],
            "last_update": self.last_update.isoformat() if self.last_update else None
        }
    
    def save_manifest(self, filepath: str):
        """Save manifest to JSON file"""
        manifest = self.export_manifest()
        with open(filepath, 'w') as f:
            json.dump(manifest, f, indent=2)
        print(f"Manifest saved to {filepath}")


class MTPPluginManager:
    """
    Main plugin manager for Ignition SCADA
    Manages multiple MTP modules
    """
    
    def __init__(self):
        self.modules: Dict[str, MTPModule] = {}
        self.update_rate = 1.0  # seconds
        self.running = False
    
    def register_module(self, module: MTPModule):
        """Register an MTP module"""
        self.modules[module.module_id] = module
        print(f"Registered module: {module.name} (ID: {module.module_id})")
    
    def unregister_module(self, module_id: str):
        """Unregister an MTP module"""
        if module_id in self.modules:
            del self.modules[module_id]
            print(f"Unregistered module: {module_id}")
    
    def send_command(self, module_id: str, service_id: str, command: ServiceCommand) -> bool:
        """Send command to specific service"""
        module = self.modules.get(module_id)
        if not module:
            print(f"Module {module_id} not found")
            return False
        
        service = module.get_service(service_id)
        if not service:
            print(f"Service {service_id} not found in module {module_id}")
            return False
        
        return service.execute_command(command)
    
    def update_cycle(self):
        """Single update cycle for all modules"""
        for module in self.modules.values():
            module.update_all()
    
    def start(self, duration: int = 10):
        """Start plugin manager (simulation mode)"""
        self.running = True
        print(f"\nMTP Plugin Manager started - Running for {duration} seconds")
        print("=" * 60)
        
        start_time = time.time()
        cycle_count = 0
        
        while self.running and (time.time() - start_time) < duration:
            cycle_count += 1
            print(f"\n--- Cycle {cycle_count} ---")
            self.update_cycle()
            time.sleep(self.update_rate)
        
        print("\n" + "=" * 60)
        print("MTP Plugin Manager stopped")
    
    def stop(self):
        """Stop plugin manager"""
        self.running = False
    
    def get_status(self) -> Dict:
        """Get overall system status"""
        return {
            "modules": len(self.modules),
            "total_services": sum(len(m.services) for m in self.modules.values()),
            "running": self.running,
            "update_rate": self.update_rate
        }


# Example usage and demonstration
def demo_mtp_plugin():
    """
    Demonstration of MTP Plugin functionality
    """
    print("MTP Plugin for Ignition SCADA - Demonstration")
    print("=" * 60)
    
    # Create plugin manager
    manager = MTPPluginManager()
    
    # Create MTP module
    reactor_module = MTPModule("MOD_001", "Batch Reactor Module", "1.0.0")
    
    # Create and add services
    dosing_service = DosageService("SRV_DOSE_01")
    heating_service = HeatingService("SRV_HEAT_01")
    
    reactor_module.add_service(dosing_service)
    reactor_module.add_service(heating_service)
    
    # Register module
    manager.register_module(reactor_module)
    
    # Set operation mode
    reactor_module.set_operation_mode(OperationMode.AUTOMATIC)
    
    # Simulate service execution
    print("\n--- Starting Services ---")
    manager.send_command("MOD_001", "SRV_DOSE_01", ServiceCommand.START)
    manager.send_command("MOD_001", "SRV_HEAT_01", ServiceCommand.START)
    
    # Run simulation
    manager.start(duration=5)
    
    # Export manifest
    print("\n--- Exporting Module Manifest ---")
    manifest = reactor_module.export_manifest()
    print(json.dumps(manifest, indent=2))
    
    # Display status
    print("\n--- System Status ---")
    status = manager.get_status()
    for key, value in status.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    demo_mtp_plugin()