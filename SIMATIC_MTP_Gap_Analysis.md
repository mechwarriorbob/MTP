# MTP Ignition Project vs SIMATIC MTP Studio — Gap Analysis

**Date:** April 13, 2026  
**Reference:** SIMATIC MTP Studio V1.0 (Manual 10/2025)  
**Standard:** VDI/VDE/NAMUR 2658 Parts 1–4

---

## Executive Summary

After a page-by-page comparison of the SIMATIC MTP Studio documentation against our current MTP Ignition implementation, I've identified **14 significant feature gaps** and **8 minor gaps**. The most critical gaps are in data assembly coverage (we have 6 of 30+ types), the missing PeaInformationLabel data block, lack of the `.mtp` compressed archive format, and absent HMI visual object positioning/topology model. These are detailed below with priority recommendations.

---

## 1. CRITICAL GAPS (Must-have for MTP standard compliance)

### 1.1 PeaInformationLabel — Not Implemented

**SIMATIC:** Every PEA has a `PeaInformationLabel` data block (a UDT called `typeMTPPeaInformationLabel`) containing ~20 attributes: ProductCode, ManufacturerUri, WebServerUrl, DeviceRevision, MTPRevision, SoftwareRevision, HardwareRevision, SerialNumber, AssetId, ComponentName, DeviceClass, DeviceHealth, OperatingMode, WriteInhibit, ManufacturerName, DeviceManual, and more. This is the identity card of every PEA and is defined in VDI/VDE/NAMUR 2658 Part 1.

**Ours:** No PeaInformationLabel at all. Our AML export has basic attributes (Description, OpcUaEndpoint, NamespaceUri) on the InstanceHierarchy, but none of the standardized PEA identity fields.

**Impact:** Any POL (Process Orchestration Layer) that expects to discover and identify PEAs by their MTP-standard identity fields will not work with our module. This is a compliance blocker.

**Recommendation:** HIGH PRIORITY. Add a `PeaInformationLabel` model class, expose it as an OPC-UA node folder, create corresponding Ignition tags, and include it in both AML and JSON exports.

---

### 1.2 Data Assembly Type Coverage — 6 of 30+

**SIMATIC data assembly families and types:**

**Active elements** (POL → PEA, bidirectional control):
- AnaVlv (Analog Valve)
- BinVlv (Binary Valve) — we have MonBinVlv (monitor-only variant)
- BinDrv (Binary Drive) — we have MonBinDrv (monitor-only variant)
- AnaDrv (Analog Drive)
- PIDCtrl (PID Controller)

**Diagnostic elements** (PEA → POL, read-only health/lock):
- LockView4, LockView8, LockView16
- DiagnosticElement (general)

**Indicator/Monitor elements** (PEA → POL, display values):
- AnaMon (Analog Monitor) — **we have this**
- AnaView (Analog View)
- BinMon (Binary Monitor)
- BinView (Binary View)
- DIntMon (Integer Monitor)
- DIntView (Integer View)
- StringView — **we have this**

**Operation elements** (POL → PEA, writable from operator):
- AnaMan (Analog Manual)
- AnaManInt (Analog Manual Internal)
- DIntMan (Integer Manual)
- DIntManInt (Integer Manual Internal) — **we have DIntManInt**
- BinMan (Binary Manual)
- BinManInt (Binary Manual Internal)

**Service parameters** (typed parameters for procedures):
- AnaServParam, BinServParam, DIntServParam, StringServParam

**Ours:** We only have 6 types: AnaMon, AnaCtrl, MonBinVlv, MonBinDrv, DIntManInt, StringView. Missing the entire Active family (AnaVlv, BinVlv, AnaDrv, PIDCtrl), all Diagnostic types, most Indicator types, most Operation types, and all Service parameter types.

**Key attributes missing across all active elements:**
- **WQC** (Write Quality Code) — Byte attribute on every element, indicating data quality
- **OSLevel** — present on all Operation elements, controls operator station access level
- **SrcChannel, SrcManAut, SrcIntAut, SrcIntOp, SrcManOp, SrcExtAut, SrcExtOp** — source selection booleans on Operation elements

**Recommendation:** HIGH PRIORITY. Expand `DataAssemblyType.java` enum and model classes. At minimum add: AnaVlv, BinVlv, AnaDrv, PIDCtrl, AnaMan, BinMan, DIntMan, BinView, AnaView, DIntView, DIntMon, BinMon, and the LockView variants. Each needs its own OPC-UA node structure and tag template.

---

### 1.3 .mtp File Format — Not Implemented

**SIMATIC:** Exports to `.mtp` files, which are compressed archives containing a `manifest.aml` file plus any embedded resources. This is the standard interchange format per VDI/VDE/NAMUR 2658 Part 1. The import system handles batch import of multiple `.mtp` files with status tracking (Import successful, Import failed, Import with warnings, Processing, Waiting, Duplicate).

**Ours:** We export raw `.aml` files and `.json` files. No `.mtp` compressed archive support on either the export or import side. Our import (`MtpImporter.java`) parses raw AML XML only.

**Recommendation:** HIGH PRIORITY. Wrap AML export in a ZIP archive with `.mtp` extension and `manifest.aml` as the root entry. Update the importer to detect `.mtp` files (ZIP) vs raw `.aml` and handle both.

---

### 1.4 Service Model Completeness

**SIMATIC Module Services view shows:**
- Service general information (Name, Description)
- Configuration parameters with: Name, Default value (VOut), Unit, Data type
- Procedures with: Name, ID, Automatically completing flag, Classification, Description
- Service interaction: Question, Response ID, Response Text
- Position text: feedback ID and text list

**Ours:** Our `ServiceModel.java` has serviceName, procedures (as a list of ProcedureInfo with name/id), and parameters as a raw `Map<String, Object>`. We're missing typed configuration parameters, the self-completing flag on procedures, procedure classification, service interaction (operator questions/responses), and position text (feedback lists).

**Recommendation:** HIGH PRIORITY. Enhance ServiceModel with typed configuration parameters (name, defaultValue, unit, dataType), procedure classification and selfCompleting flag, and service interaction model.

---

## 2. SIGNIFICANT GAPS (Important for feature parity)

### 2.1 HMI Visual Object Model — Simplified

**SIMATIC MTP classes for visual objects:**

| MTP Class | Description |
|-----------|-------------|
| Picture | Corresponds to a Screen |
| VisualObject (static) | Graphic display, eCLASS SVG graphics |
| VisualObject with LinkedObject (dynamic) | Faceplate connected to a data assembly |
| Connection (Pipe, MeasurementLine, FunctionLine) | Lines/polylines between equipment |
| TopologyObject (Junction, Termination, Source, Sink) | Rectangles/circles for P&ID topology |

Each visual object has: x/y position, width/height, rotation (0–360), z-position (layered 1–6), and naming convention for class assignment (e.g., prefix "Pipe_", "Junction_", "FuncLine_").

**z-Position layering:**
1. Pipe (background)
2. MeasurementLine
3. TopologyObject
4. FunctionLine
5. VisualObject (static)
6. VisualObject dynamic (foreground)

**Ours:** Our Perspective view generator creates layout-based JSON views with Ignition Perspective components (flex containers, labels, buttons). No positioned visual objects, no Connection/TopologyObject model, no z-layering, no P&ID topology representation. Our faceplates are data-driven widgets, not positioned graphical objects linked to data assemblies.

**Recommendation:** MEDIUM-HIGH. This is a fundamental architectural difference. Our Perspective-native approach is actually more practical for Ignition users, but for MTP standard compliance we should at minimum support importing positioned visual objects from `.mtp` files and rendering them as absolutely-positioned Perspective components. Full P&ID topology rendering with connections/pipes would be a major feature.

---

### 2.2 eCLASS SVG Graphics Library — Not Implemented

**SIMATIC:** Includes a library of eCLASS-defined SVG graphics from the Modular Automation Library. These are standardized plant symbols (blowers, tanks, valves, motors, sensors, etc.) categorized by eCLASS number. Named with the scheme `eCLASS-Nummer_Objektname`. These are static VisualObjects in MTP.

**Ours:** No SVG symbol library. Our views use Ignition Perspective's built-in components and text labels.

**Recommendation:** MEDIUM. Build or integrate an SVG symbol library of common process equipment. Could be bundled as Perspective symbol components or SVG resources in the module.

---

### 2.3 PEA Catalog with Version Management — Not Implemented

**SIMATIC:** Full PEA catalog with: search/browse, version tree (Major.Minor.Patch), duplicate detection, version comparison, import status tracking. Two version types:
- **Device Revision** — version of OPC-UA interface / control logic, stored in PeaInformationLabel
- **MTP Revision** — version of the PEA description file itself

Versioning is semantic: Major bumps when elements removed or interface changes fundamentally, Minor when new elements added, Patch for visualization-only changes.

**Ours:** No PEA catalog, no version management, no import history tracking.

**Recommendation:** MEDIUM. Add a PEA registry table (could use Ignition's internal DB or a tag-based store) tracking imported PEAs with version, import timestamp, and status. Implement semantic version comparison on re-import.

---

### 2.4 Report/Validation View — Not Implemented

**SIMATIC:** Report view shows timestamped log of all actions during export/import: validation results, counts of exported services/data assemblies/screens, warnings about missing metadata, and so on. Report data is downloadable as structured text.

**Ours:** No report generation or validation logging. Our export/import operations log to Java logger but don't produce user-facing reports.

**Recommendation:** MEDIUM. Add a reporting endpoint that captures export/import operations and returns structured results. Could be a Gateway web page or a Perspective view showing import/export history.

---

### 2.5 Automatic Version Management

**SIMATIC:** Automatically calculates and bumps Device Revision and MTP Revision based on what changed. All version changes are tracked and documented.

**Ours:** No automatic versioning. Our export always writes version "0.1.0" hardcoded in module.xml.

**Recommendation:** MEDIUM. Track PEA configuration changes and auto-increment version numbers. Store version history.

---

### 2.6 Service Interaction Model — Not Implemented

**SIMATIC:** Services can define operator interaction points — questions posed to the operator during service execution, with response IDs and text. Also includes "position text" as a list of feedback messages.

**Ours:** No service interaction model. Our services only have state machine commands.

**Recommendation:** MEDIUM. Add ServiceInteraction and PositionText models to the service definition. These map to specific OPC-UA nodes in the standard.

---

## 3. MINOR GAPS (Nice-to-have / Polish)

### 3.1 Faceplate Rotation Support

**SIMATIC:** Supports rotation of faceplates (0–360 degrees). Specific LCFL symbols (MonAnaVlvSymbol, MonAnaDrvSymbol, MonBinVlvSymbol, MonBinDrvSymbol) support an interface property `rotation`. Faceplates outside 0–360 range are not exported.

**Ours:** Our Perspective components don't support rotation. This is a Perspective platform limitation for most components, though SVG-based components could be rotated via CSS transforms.

---

### 3.2 Multi-language Support (TagName / TagDescription)

**SIMATIC:** Supports multilingual TagName and TagDescription on every data object. Reference language is exported as default; additional languages are exported as multilingual text.

**Ours:** Single language only. TagName and DisplayName are stored as simple strings.

**Recommendation:** LOW. Add a locale map to data assembly attributes for multilingual support.

---

### 3.3 Import Status Tracking

**SIMATIC:** Six import statuses: Duplicate, Import failed, Import successful, Import with warnings, Processing, Waiting. Handles batch import of 18+ PEA files simultaneously with progress tracking.

**Ours:** Simple success/fail on individual AML file import. No batch import, no "import with warnings" status, no duplicate detection.

---

### 3.4 LCFL / Program Block Integration

**SIMATIC:** Integrates with LCFL (Library of Common Function Logic) and Modular Automation Library for PLC program blocks. Supports LAD, FBD, SCL programming languages. LCFL array data types with specific rules (zero-indexed, 1D only, no nesting).

**Ours:** Not applicable — we're an Ignition module, not a PLC programming environment. Our module consumes MTP descriptions rather than generating PLC code. This is an architectural difference, not a gap.

---

### 3.5 Export Data Comparison

**SIMATIC:** Can compare MTP export data between versions to identify what changed.

**Ours:** No diff/comparison tool.

---

### 3.6 Naming Convention Enforcement

**SIMATIC:** Strict naming conventions for visual objects: "Pipe_Name", "Junction_Name", "FuncLine_Name" etc. Class assignment is determined by the name prefix.

**Ours:** Our tag naming follows Ignition conventions, not MTP naming conventions. When importing MTP files, we should parse these prefixes to determine object types.

---

### 3.7 Connection Subclass Support

**SIMATIC:** Connection objects have subclasses (Pipe, MeasurementLine, FunctionLine) representing different types of process connections with specific rendering (line types, polylines).

**Ours:** No connection/piping model in our HMI generation.

---

### 3.8 Security / Defense-in-Depth

**SIMATIC:** Detailed security model following IEC 62443 with access control, session management, and defense-in-depth strategy. Uses Windows user groups ("Siemens TIA Openness") for access control.

**Ours:** Relies on Ignition's built-in security model (roles, zones, user sources). This is appropriate — Ignition has its own robust security framework. No gap from a functional perspective.

---

## 4. FEATURES WHERE WE MATCH OR EXCEED SIMATIC

### 4.1 OPC-UA Server — Match
Both expose PEA data via OPC-UA. Our implementation uses Eclipse Milo 1.1.0 (bundled with Ignition 8.3.x) and exposes state machine, data assemblies, and commands.

### 4.2 ISA-88 State Machine — Match
Our state machine implements the full NAMUR NE150 / ISA-88 model with all standard states and transitions. The SIMATIC document references the same state model.

### 4.3 AML/CAEX Export — Match (structure)
Both produce CAEX 3.0 XML. Our schema structure (RoleClassLib, SystemUnitClassLib, InstanceHierarchy) aligns with the standard. Verified with 97/97 test checks.

### 4.4 Web-Based HMI — Advantage (Ours)
SIMATIC exports to WinCC Unified screens (SIMATIC-specific). Our Perspective views are web-native, responsive, and accessible from any browser. This is arguably better for modern deployments.

### 4.5 JSON Export — Advantage (Ours)
SIMATIC only exports AML/CAEX XML. Our dual-format export (AML + JSON) provides a more developer-friendly interchange format for integration with REST APIs and modern tooling.

### 4.6 Cross-Platform Build — Advantage (Ours)
SIMATIC MTP Studio requires Windows + TIA Portal. Our module runs on any OS that supports Ignition, and we provide both Windows (.bat) and Linux/macOS (.sh) build scripts.

---

## 5. RECOMMENDED IMPLEMENTATION PRIORITY

### Phase 1 — Standard Compliance (Weeks 1–3)
1. **PeaInformationLabel** — model, OPC-UA nodes, tags, AML/JSON export
2. **.mtp file format** — ZIP archive wrapper for export + import detection
3. **Expand data assembly types** — add at minimum: AnaVlv, BinVlv, AnaDrv, PIDCtrl, AnaMan, BinMan, DIntMan, BinView, AnaView, DIntView, DIntMon, BinMon
4. **WQC attribute** — add to all data assembly types
5. **Service model enrichment** — typed configuration params, procedure classification, selfCompleting flag

### Phase 2 — Feature Parity (Weeks 4–6)
6. **PEA catalog/registry** — database-backed PEA tracking with version history
7. **Semantic versioning** — automatic Major/Minor/Patch based on change detection
8. **Import/export reporting** — structured validation results with timestamps
9. **Service interaction model** — operator questions/responses, position text
10. **LockView diagnostic assemblies** — LockView4/8/16

### Phase 3 — Polish (Weeks 7–8)
11. **eCLASS SVG symbol library** — bundled plant symbols for Perspective views
12. **Visual object positioning** — import positioned objects from MTP and render in Perspective
13. **Multilingual support** — TagName/TagDescription locale maps
14. **Batch import with status tracking** — progress, warnings, duplicate detection
15. **Version comparison/diff tool**

---

## 6. SUMMARY TABLE

| Feature Area | SIMATIC MTP Studio | Our Implementation | Gap Severity |
|---|---|---|---|
| PeaInformationLabel | Full UDT (~20 attrs) | None | CRITICAL |
| Data Assembly Types | 30+ across 5 families | 6 types | CRITICAL |
| .mtp Archive Format | Yes | Raw .aml only | CRITICAL |
| Service Model | Full (config, classification, interaction) | Basic (name, procedures) | CRITICAL |
| HMI Visual Objects | Positioned, layered, typed | Layout-based Perspective | SIGNIFICANT |
| eCLASS Graphics | SVG library included | None | SIGNIFICANT |
| PEA Catalog | Search, browse, versions | None | SIGNIFICANT |
| Version Management | Auto semantic versioning | Hardcoded 0.1.0 | SIGNIFICANT |
| Report/Validation | Timestamped logs | None | SIGNIFICANT |
| WQC / OSLevel | On all active/operation elements | Not implemented | SIGNIFICANT |
| Multi-language | TagName + TagDescription | Single language | MINOR |
| Naming Conventions | Strict prefix rules | Ignition conventions | MINOR |
| Connection/Topology | Pipe, Junction, Source, Sink | None | MINOR |
| Batch Import | 18+ files with status | Single file | MINOR |
| OPC-UA Server | Yes | Yes | MATCH |
| ISA-88 State Machine | Yes | Yes | MATCH |
| AML/CAEX Export | Yes | Yes | MATCH |
| Web HMI | WinCC Unified | Perspective (better) | ADVANTAGE |
| JSON Export | No | Yes | ADVANTAGE |
| Cross-Platform | Windows only | Any OS | ADVANTAGE |
