# MTP Ignition Module — Full Implementation Instructions

**Purpose:** This document contains complete, self-contained instructions for implementing the remaining SIMATIC MTP Studio feature parity gaps in the MTP Ignition module. It is designed to be handed to an AI coding assistant (or a developer) with no prior context about this project. Follow tasks in order; each task specifies exact files, code patterns, and acceptance criteria.

---

## 0. Project Context (Read First)

### What this project is
An **Ignition SCADA 8.3.4 module** (`.modl` file) that implements the VDI/VDE/NAMUR 2658 Module Type Package (MTP) standard. It provides MTP export, MTP import, an OPC-UA server for Process Equipment Assemblies (PEAs), and auto-generated Perspective HMI faceplates. The goal is feature parity with Siemens SIMATIC MTP Studio.

### Tech stack
- **Platform:** Ignition 8.3.4 (uses `jakarta.servlet`, NOT `javax.servlet`)
- **Language:** Java 17
- **Build:** Maven (`java/pom.xml`) → JAR → `scripts/package_modl.py` → `.modl`
- **OPC-UA:** Eclipse Milo 1.1.0 (bundled with Ignition; do not shade)
- **MTP Format:** AutomationML / CAEX 3.0 (IEC 62424) XML
- **HMI:** Ignition Perspective (JSON view definitions)
- **Package ID:** `com.test.mtp.heater`

### Repository layout (relevant files only)
```
mtp_ignition_project/
├── java/
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/test/mtp/heater/
│       │   ├── GatewayHook.java              # Ignition module entry point
│       │   ├── MtpModuleContext.java         # Shared context (OPC-UA, tags, engine)
│       │   ├── MtpNamespace.java             # OPC-UA namespace builder
│       │   ├── MtpOpcUaServer.java           # OPC-UA server lifecycle
│       │   ├── MtpServiceEngine.java         # ISA-88 state machine execution
│       │   ├── MtpTagManager.java            # Ignition tag provider integration
│       │   ├── model/
│       │   │   ├── DataAssemblyType.java     # Enum: 6 types currently
│       │   │   ├── MtpDataAssembly.java
│       │   │   ├── MtpModel.java             # Root PEA model
│       │   │   ├── MtpProcedure.java
│       │   │   └── MtpService.java
│       │   ├── export_/
│       │   │   ├── CaexWriter.java           # AML/CAEX XML export
│       │   │   ├── MtpJsonWriter.java        # JSON export
│       │   │   ├── MtpExporter.java          # Orchestrator
│       │   │   └── MtpExportServlet.java     # HTTP endpoint
│       │   ├── import_/
│       │   │   ├── CaexReader.java
│       │   │   ├── MtpJsonReader.java
│       │   │   ├── MtpImporter.java
│       │   │   └── MtpImportServlet.java
│       │   └── faceplate/
│       │       ├── MtpFaceplateGenerator.java
│       │       ├── PerspectiveViewBuilder.java
│       │       └── StateMachineSvgBuilder.java
│       └── resources/
│           └── module.xml                    # Ignition module descriptor
├── scripts/
│   ├── package_modl.py                       # Builds .modl from JAR + module.xml + samples
│   └── install_ignition_sdk.py
├── samples/                                  # Generated sample AML/JSON/views
├── generate_samples.py
├── build_module.sh                           # Linux/macOS build
├── build_module.bat                          # Windows build
└── SIMATIC_MTP_Gap_Analysis.md               # Detailed gap analysis (reference)
```

### Build commands
```bash
# Linux/macOS
./build_module.sh

# Windows
build_module.bat

# Output: target/mtp-heater-0.1.0.modl
```

### Current state (baseline)
- 22 Java source files, all compile cleanly
- 6 data assembly types: `AnaMon, AnaCtrl, MonBinVlv, MonBinDrv, DIntManInt, StringView`
- Exports raw `.aml` (CAEX 3.0) and `.json` files — NO `.mtp` compressed format
- Imports raw `.aml` files only
- Perspective faceplates auto-generated (layout-based, not positioned)
- OPC-UA server exposes PEA data
- ISA-88 state machine (18 states) fully implemented
- NO PeaInformationLabel
- NO PEA catalog / version management
- NO eCLASS SVG library
- NO report/validation view

### Standard references
- **VDI/VDE/NAMUR 2658 Part 1** — General concept, interfaces, `manifest.aml`, PeaInformationLabel
- **VDI/VDE/NAMUR 2658 Part 2** — Modelling of human-machine-interfaces
- **VDI/VDE/NAMUR 2658 Part 3** — Library for data objects (Data Assemblies)
- **VDI/VDE/NAMUR 2658 Part 4** — Module services
- **ISA-88 / NAMUR NE150** — State machine (18 states)
- **IEC 62424** — CAEX format
- **IEC 62541** — OPC-UA

---

## 1. Global Coding Rules

1. **Use `jakarta.servlet.*`**, never `javax.servlet.*`. Ignition 8.3 uses Jakarta.
2. **Do not shade Eclipse Milo** in `pom.xml` — it's provided by Ignition at runtime.
3. **CAEX namespace:** `http://www.dke.de/CAEX` (version 3.0).
4. **AML role classes** must reference MTP role libraries: `MTPDataObjectSUCLib`, `MTPServiceSUCLib`, `MTPHMIObjectSUCLib`.
5. **All OPC-UA nodes** must be added under a single namespace index owned by `MtpNamespace`.
6. **Tag paths:** `[default]MTP/{PeaName}/{DataAssemblyName}/{AttributeName}`.
7. **JSON schema version:** bump `mtpVersion` field in JSON exports when schema changes.
8. **Never hardcode paths** — use `MtpModuleContext.getDataDir()` for file locations.
9. **All public model classes** must have: no-arg constructor, getters/setters, `toJson()` method, `fromJson(JsonObject)` static factory.
10. **Unit tests:** place under `java/src/test/java/`, use JUnit 5.

---

## 2. Task List — Execute in Order

Each task is self-contained. Mark it done and move to the next. Run `./build_module.sh` after each task to verify compilation. Run `python3 verify_samples.py` (if present) or the equivalent to verify sample files still generate correctly.

---

### TASK 1: Add PeaInformationLabel Model and OPC-UA Nodes

**Goal:** Implement the VDI/VDE/NAMUR 2658 Part 1 PeaInformationLabel data block with ~20 standardized identity attributes, expose it via OPC-UA, and include it in AML and JSON exports.

#### 1.1 Create model class
**File:** `java/src/main/java/com/test/mtp/heater/model/PeaInformationLabel.java`

Fields (all `String` unless noted):
```
productCode         - required, unique identifier within manufacturer
manufacturerUri     - required, URI of manufacturer (e.g., "https://example.com/")
manufacturerName
componentName
webServerUrl
deviceRevision      - semantic version (e.g., "1.0.0")
mtpRevision         - semantic version
softwareRevision
hardwareRevision
serialNumber
assetId
deviceClass
deviceHealth        - enum: NORMAL, FAILURE, CHECK_FUNCTION, OFF_SPEC, MAINTENANCE_REQUIRED
operatingMode       - int
writeInhibit        - boolean
deviceManual        - URL to PDF
model               - model number
productInstanceUri
revisionCounter     - int
```

Requirements:
- Implement `toJson()` returning a `JsonObject` with all fields.
- Implement `static PeaInformationLabel fromJson(JsonObject)`.
- Implement `validate()` method that throws `IllegalStateException` if required fields (productCode, manufacturerUri, deviceRevision, mtpRevision) are missing.
- Add builder pattern (`PeaInformationLabel.builder().productCode(...).build()`).

#### 1.2 Add to root model
**File:** `java/src/main/java/com/test/mtp/heater/model/MtpModel.java`

Add:
```java
private PeaInformationLabel peaInformationLabel;
// getter/setter
```

Update `toJson()` / `fromJson()` to round-trip this field.

#### 1.3 Expose via OPC-UA
**File:** `java/src/main/java/com/test/mtp/heater/MtpNamespace.java`

Add a new method `buildPeaInformationLabelFolder(UaFolderNode peaRoot, PeaInformationLabel label)` that:
- Creates a folder node `PeaInformationLabel` under the PEA root
- Adds one variable node per field (use `UaVariableNode.builder()`)
- Sets correct `BuiltinDataType` per field (String → `String`, int → `Int32`, boolean → `Boolean`)
- Marks all nodes as read-only (`AccessLevel.READ_ONLY`)
- Values are backed by the model object (update in place when the model changes)

Call this method from wherever the PEA root is built (find the existing call site for data assemblies).

#### 1.4 Generate Ignition tags
**File:** `java/src/main/java/com/test/mtp/heater/MtpTagManager.java`

Add method `createPeaInformationLabelTags(String peaName, PeaInformationLabel label)` that creates tags at:
```
[default]MTP/{peaName}/PeaInformationLabel/ProductCode
[default]MTP/{peaName}/PeaInformationLabel/ManufacturerUri
... etc for each field
```

Use the existing tag creation pattern in the file (copy the structure used for data assembly tags).

#### 1.5 Include in AML export
**File:** `java/src/main/java/com/test/mtp/heater/export_/CaexWriter.java`

In the InstanceHierarchy, add an `InternalElement` named `PeaInformationLabel` with `RefBaseSystemUnitPath="MTPDataObjectSUCLib/PeaInformationLabel"` containing one `Attribute` element per field:
```xml
<InternalElement Name="PeaInformationLabel" ID="...">
  <Attribute Name="ProductCode" AttributeDataType="xs:string">
    <Value>PEA-HEAT-001</Value>
  </Attribute>
  ...
  <SupportedRoleClass RefRoleClassPath="MTPDataObjectSUCLib/RoleClass/PeaInformationLabel"/>
</InternalElement>
```

Also register the role class in the RoleClassLib section if not already present.

#### 1.6 Include in JSON export
**File:** `java/src/main/java/com/test/mtp/heater/export_/MtpJsonWriter.java`

Add `peaInformationLabel` object to the root JSON structure containing all fields.

#### 1.7 Include in imports
**Files:** `CaexReader.java`, `MtpJsonReader.java`

Parse the PeaInformationLabel section if present; call `label.validate()` after parsing and log warnings (not errors) on missing fields for backward compatibility.

#### 1.8 Update sample generator
**File:** `generate_samples.py`

Add a `peaInformationLabel` section to the generated `HeaterPEA_MTP.json` with:
```json
{
  "productCode": "PEA-HEAT-001",
  "manufacturerUri": "https://test.com/",
  "manufacturerName": "Test Corp",
  "componentName": "Heater PEA",
  "webServerUrl": "http://heater.local:8088",
  "deviceRevision": "1.0.0",
  "mtpRevision": "1.0.0",
  "softwareRevision": "0.1.0",
  "hardwareRevision": "A1",
  "serialNumber": "SN-0001",
  "assetId": "ASSET-H001",
  "deviceClass": "ProcessEquipmentAssembly",
  "deviceHealth": "NORMAL",
  "operatingMode": 0,
  "writeInhibit": false
}
```

Re-run `python3 generate_samples.py` and verify the AML file contains the new InternalElement.

#### Acceptance criteria
- [ ] `./build_module.sh` succeeds
- [ ] Sample AML contains `<InternalElement Name="PeaInformationLabel">` with ≥ 15 Attribute children
- [ ] Sample JSON contains top-level `peaInformationLabel` object
- [ ] OPC-UA browser shows `PeaInformationLabel` folder with 15+ read-only variables
- [ ] Import round-trip preserves all fields

---

### TASK 2: Support `.mtp` Compressed Archive Format

**Goal:** Export to `.mtp` files (ZIP archives containing `manifest.aml`) and import from both `.mtp` archives and raw `.aml` files.

#### 2.1 Create archive writer
**File:** `java/src/main/java/com/test/mtp/heater/export_/MtpArchiveWriter.java`

```java
public class MtpArchiveWriter {
    public static void writeArchive(File outputMtpFile, String amlContent,
                                    Map<String, byte[]> additionalResources) throws IOException {
        try (FileOutputStream fos = new FileOutputStream(outputMtpFile);
             ZipOutputStream zos = new ZipOutputStream(fos)) {
            // Root entry must be manifest.aml
            ZipEntry manifest = new ZipEntry("manifest.aml");
            zos.putNextEntry(manifest);
            zos.write(amlContent.getBytes(StandardCharsets.UTF_8));
            zos.closeEntry();

            // Any additional resources (SVG graphics, images, etc.)
            if (additionalResources != null) {
                for (Map.Entry<String, byte[]> e : additionalResources.entrySet()) {
                    ZipEntry entry = new ZipEntry(e.getKey());
                    zos.putNextEntry(entry);
                    zos.write(e.getValue());
                    zos.closeEntry();
                }
            }
        }
    }
}
```

#### 2.2 Update MtpExporter
**File:** `java/src/main/java/com/test/mtp/heater/export_/MtpExporter.java`

Add method `exportMtpArchive(MtpModel model, File outputFile)`:
- Generate AML content via `CaexWriter`
- Call `MtpArchiveWriter.writeArchive(outputFile, aml, null)`
- Return the file

Keep the existing `exportAml()` method for raw AML export.

#### 2.3 Update export servlet
**File:** `java/src/main/java/com/test/mtp/heater/export_/MtpExportServlet.java`

Add a query parameter `?format=mtp|aml|json` (default `mtp`). Route to the correct exporter and set Content-Type:
- `mtp` → `application/octet-stream`, filename `{peaName}.mtp`
- `aml` → `application/xml`, filename `{peaName}.aml`
- `json` → `application/json`, filename `{peaName}.json`

#### 2.4 Create archive reader
**File:** `java/src/main/java/com/test/mtp/heater/import_/MtpArchiveReader.java`

```java
public class MtpArchiveReader {
    public static String readManifest(File mtpFile) throws IOException {
        try (ZipFile zip = new ZipFile(mtpFile)) {
            ZipEntry manifest = zip.getEntry("manifest.aml");
            if (manifest == null) {
                throw new IOException("Invalid .mtp file: missing manifest.aml");
            }
            try (InputStream is = zip.getInputStream(manifest)) {
                return new String(is.readAllBytes(), StandardCharsets.UTF_8);
            }
        }
    }

    public static Map<String, byte[]> readAllResources(File mtpFile) throws IOException {
        // return map of entry name → bytes, excluding manifest.aml
    }
}
```

#### 2.5 Update MtpImporter
**File:** `java/src/main/java/com/test/mtp/heater/import_/MtpImporter.java`

Add file-type detection:
```java
public MtpModel importFile(File file) throws IOException {
    String name = file.getName().toLowerCase();
    if (name.endsWith(".mtp")) {
        String aml = MtpArchiveReader.readManifest(file);
        return CaexReader.parse(aml);
    } else if (name.endsWith(".aml")) {
        return CaexReader.parse(Files.readString(file.toPath()));
    } else if (name.endsWith(".json")) {
        return MtpJsonReader.parse(Files.readString(file.toPath()));
    } else {
        // Try to detect by magic bytes (PK\x03\x04 = ZIP)
        byte[] header = new byte[4];
        try (FileInputStream fis = new FileInputStream(file)) { fis.read(header); }
        if (header[0] == 'P' && header[1] == 'K') {
            return importFile(renameWithExtension(file, ".mtp"));
        }
        throw new IOException("Unsupported file type: " + name);
    }
}
```

#### 2.6 Update sample generator
Generate `samples/HeaterPEA_MTP.mtp` in addition to the existing `.aml`.

#### Acceptance criteria
- [ ] `samples/HeaterPEA_MTP.mtp` exists and is a valid ZIP with `manifest.aml` at the root
- [ ] Import of the `.mtp` file produces the same MtpModel as import of the `.aml`
- [ ] Export servlet responds to `?format=mtp` with valid archive
- [ ] `unzip -l samples/HeaterPEA_MTP.mtp` lists `manifest.aml`

---

### TASK 3: Expand Data Assembly Type Coverage

**Goal:** Grow `DataAssemblyType` from 6 to 20+ types covering all five SIMATIC families.

#### 3.1 Update enum
**File:** `java/src/main/java/com/test/mtp/heater/model/DataAssemblyType.java`

Replace enum with:
```java
public enum DataAssemblyType {
    // --- Active elements (bidirectional control) ---
    AnaVlv("ActiveElement", "Analog valve"),
    BinVlv("ActiveElement", "Binary valve"),
    AnaDrv("ActiveElement", "Analog drive"),
    BinDrv("ActiveElement", "Binary drive"),
    PIDCtrl("ActiveElement", "PID controller"),

    // --- Diagnostic elements ---
    LockView4("DiagnosticElement", "Interlock view (4 inputs)"),
    LockView8("DiagnosticElement", "Interlock view (8 inputs)"),
    LockView16("DiagnosticElement", "Interlock view (16 inputs)"),

    // --- Indicator / Monitor elements (read-only displays) ---
    AnaMon("IndicatorElement", "Analog monitor"),
    AnaView("IndicatorElement", "Analog view"),
    BinMon("IndicatorElement", "Binary monitor"),
    BinView("IndicatorElement", "Binary view"),
    DIntMon("IndicatorElement", "Integer monitor"),
    DIntView("IndicatorElement", "Integer view"),
    StringView("IndicatorElement", "String view"),

    // --- Operation elements (operator-writable) ---
    AnaMan("OperationElement", "Analog manual"),
    AnaManInt("OperationElement", "Analog manual internal"),
    BinMan("OperationElement", "Binary manual"),
    BinManInt("OperationElement", "Binary manual internal"),
    DIntMan("OperationElement", "Integer manual"),
    DIntManInt("OperationElement", "Integer manual internal"),

    // --- Service parameters ---
    AnaServParam("ServiceParameter", "Analog service parameter"),
    BinServParam("ServiceParameter", "Binary service parameter"),
    DIntServParam("ServiceParameter", "Integer service parameter"),
    StringServParam("ServiceParameter", "String service parameter"),

    // --- Legacy (kept for backward compatibility) ---
    AnaCtrl("ActiveElement", "Legacy analog control (use PIDCtrl)"),
    MonBinVlv("ActiveElement", "Legacy monitor binary valve (use BinVlv)"),
    MonBinDrv("ActiveElement", "Legacy monitor binary drive (use BinDrv)");

    private final String family;
    private final String description;

    DataAssemblyType(String family, String description) {
        this.family = family;
        this.description = description;
    }
    public String getFamily() { return family; }
    public String getDescription() { return description; }
}
```

#### 3.2 Attribute templates per type
**File:** `java/src/main/java/com/test/mtp/heater/model/DataAssemblyAttributes.java` (new)

Create a registry that returns the standardized attribute list per type. Reference attributes per SIMATIC (abbreviated list — look at the SIMATIC docs for the full set per type):

```java
public class DataAssemblyAttributes {
    public static final Map<DataAssemblyType, List<AttrDef>> TEMPLATES = new HashMap<>();

    static {
        // Every active/operation element has:
        //   WQC (Byte, PEA→POL, quality code)
        //
        // Every operation element ALSO has:
        //   OSLevel (Byte, POL→PEA)
        //   SrcChannel, SrcManAut, SrcIntAut, SrcIntOp, SrcManOp, SrcExtAut, SrcExtOp (Bool)
        //
        // AnaVlv (example):
        //   WQC, OSLevel, SafePos (Bool), SafePosEn (Bool), SafePosAct (Bool),
        //   OpenAut, OpenOp, OpenMan, CloseAut, CloseOp, CloseMan (Bool),
        //   Ctrl (Bool), PosCtrl (Real), PosFbk (Real), PosRbk (Real),
        //   PosMin (Real), PosMax (Real), PosUnit (Int),
        //   OpenFbkCalc, OpenFbk, CloseFbkCalc, CloseFbk (Bool)
        //
        // PIDCtrl:
        //   WQC, OSLevel, PV (Real), PVSclMin, PVSclMax, PVUnit,
        //   SP (Real), SPMan, SPInt, SPMin, SPMax, SPSclMin, SPSclMax, SPUnit,
        //   MV (Real), MVMan, MVMin, MVMax, MVUnit,
        //   P, Ti, Td (Real),
        //   ModAut, ModMan, ModOp, ModInt (Bool)
        //
        // (Fill in full attribute lists for every type — consult SIMATIC MTP Studio
        //  documentation or VDI/VDE/NAMUR 2658 Part 3 reference tables.)
    }

    public static class AttrDef {
        public final String name;
        public final String type;   // "Bool", "Byte", "Int", "Real", "String"
        public final String access; // "POL→PEA" (writable) or "POL←PEA" (read-only)
        public final Object defaultValue;

        public AttrDef(String name, String type, String access, Object defaultValue) {
            this.name = name; this.type = type;
            this.access = access; this.defaultValue = defaultValue;
        }
    }
}
```

**CRITICAL:** Get the full attribute list for each type from the VDI/VDE/NAMUR 2658 Part 3 reference. The SIMATIC MTP Studio PDF section 5.3.4 shows the HMI visualization table. Consult: https://www.namur.net/ for the normative list. As a starting point, every Active element must have WQC, and every Operation element must have WQC, OSLevel, and the Src* selectors.

#### 3.3 Wire into OPC-UA namespace
Update `MtpNamespace.java` to iterate `DataAssemblyAttributes.TEMPLATES.get(type)` and create one variable node per attribute. Set access level based on the `access` field.

#### 3.4 Wire into tag manager
Update `MtpTagManager.java` similarly — create one tag per attribute under `[default]MTP/{peaName}/{assemblyName}/{attrName}`.

#### 3.5 Wire into AML writer
`CaexWriter.java` must emit one `<Attribute>` element per template attribute inside each data assembly's `InternalElement`.

#### 3.6 Update sample generator
Add at least one sample instance of `AnaVlv`, `BinVlv`, `PIDCtrl`, `AnaMan`, and `BinMan` to `generate_samples.py`.

#### Acceptance criteria
- [ ] `DataAssemblyType.values().length` ≥ 20
- [ ] Every data assembly type has a non-empty attribute template
- [ ] Every Active and Operation element template includes `WQC`
- [ ] Every Operation element template includes `OSLevel`
- [ ] Sample AML passes CAEX schema validation

---

### TASK 4: Service Model Enrichment

**Goal:** Support typed configuration parameters, procedure classification, self-completing flag, and service interaction.

#### 4.1 Update MtpProcedure
**File:** `java/src/main/java/com/test/mtp/heater/model/MtpProcedure.java`

Add fields:
```java
private int id;
private boolean selfCompleting;  // "Automatically completing" in SIMATIC
private String classification;   // e.g., "Default", "PriorityHigh"
private String description;
private List<ServiceParameter> configParameters;
```

Create `ServiceParameter` class with: `name`, `defaultValue`, `unit`, `dataType`, `min`, `max`.

#### 4.2 Update MtpService
**File:** `java/src/main/java/com/test/mtp/heater/model/MtpService.java`

Add:
```java
private String description;
private List<ServiceInteraction> interactions;
private List<PositionText> positionTexts;
```

Create companion classes:
```java
public class ServiceInteraction {
    private int id;
    private String question;        // shown to operator
    private List<InteractionResponse> responses;
}
public class InteractionResponse {
    private int id;
    private String text;
}
public class PositionText {
    private int id;
    private String text;
}
```

#### 4.3 Serialization
Update `toJson()` and `fromJson()` for MtpService, MtpProcedure, and all new companion classes.

#### 4.4 AML export
`CaexWriter.java` must emit Services with:
- `<InternalElement Name="{serviceName}">` with `SupportedRoleClass` → `MTPServiceSUCLib/ServiceClass`
- Child `<InternalElement>` per procedure with ID, selfCompleting, classification as attributes
- Child `<InternalElement>` per config parameter
- Child `<InternalElement>` per service interaction with question + responses as attributes

#### 4.5 Update sample generator
Add at least one procedure with config parameters and one with a service interaction to the sample.

#### Acceptance criteria
- [ ] Sample JSON services include `configParameters`, `selfCompleting`, `classification`
- [ ] Sample JSON services include at least one `interactions` entry
- [ ] AML round-trip preserves all new fields
- [ ] OPC-UA nodes for services include sub-nodes for parameters and interactions

---

### TASK 5: PEA Catalog and Version Management

**Goal:** Persistent registry of imported PEAs with semantic versioning.

#### 5.1 Storage
**File:** `java/src/main/java/com/test/mtp/heater/catalog/PeaCatalog.java`

Back the catalog with a JSON file at `{dataDir}/pea-catalog.json`. Each entry:
```json
{
  "productCode": "PEA-HEAT-001",
  "manufacturerUri": "https://test.com/",
  "versions": [
    {
      "deviceRevision": "1.0.0",
      "mtpRevision": "1.0.0",
      "importedAt": "2026-04-13T10:00:00Z",
      "sourceFile": "HeaterPEA_MTP.mtp",
      "status": "IMPORT_SUCCESSFUL",
      "warnings": []
    }
  ]
}
```

Key operations:
```java
public class PeaCatalog {
    public void register(PeaInformationLabel label, String sourceFile, ImportStatus status, List<String> warnings);
    public List<CatalogEntry> search(String query);
    public List<CatalogEntry> listAll();
    public Optional<CatalogEntry> findByProductCode(String productCode, String manufacturerUri);
    public CompareResult compareVersions(String productCode, String v1, String v2);
    public boolean isDuplicate(PeaInformationLabel label);
}
```

#### 5.2 Import status enum
```java
public enum ImportStatus {
    IMPORT_SUCCESSFUL,
    IMPORT_WITH_WARNINGS,
    IMPORT_FAILED,
    DUPLICATE,
    PROCESSING,
    WAITING
}
```

#### 5.3 Semantic version calculator
**File:** `java/src/main/java/com/test/mtp/heater/catalog/SemanticVersion.java`

```java
public class SemanticVersion implements Comparable<SemanticVersion> {
    private final int major;
    private final int minor;
    private final int patch;

    public static SemanticVersion parse(String s);
    public SemanticVersion bumpMajor();  // element removed or interface change
    public SemanticVersion bumpMinor();  // element added
    public SemanticVersion bumpPatch();  // visualization only
    // equals, hashCode, compareTo, toString
}
```

#### 5.4 Auto-versioning on export
When exporting, compare current model to the last-exported model (stored in catalog):
- If any data assembly removed or OPC-UA interface changed → bump major
- If any new data assembly or attribute added → bump minor
- If only faceplate/description changes → bump patch
- Write the new version back into `peaInformationLabel.deviceRevision` and `peaInformationLabel.mtpRevision`

#### 5.5 Register on import
`MtpImporter.importFile(File)` must call `peaCatalog.register(...)` after successful parse.

#### 5.6 Catalog HTTP endpoint
**File:** `java/src/main/java/com/test/mtp/heater/catalog/CatalogServlet.java`

GET `/system/mtp/catalog` → JSON list of all catalog entries  
GET `/system/mtp/catalog?search=Heater` → filtered list  
GET `/system/mtp/catalog/{productCode}` → single entry with version history

Register the servlet in `GatewayHook.java` alongside existing servlets.

#### Acceptance criteria
- [ ] Importing the sample `.mtp` twice marks the second import as `DUPLICATE`
- [ ] Catalog JSON file persists across module restarts
- [ ] Export bumps patch version when only sample descriptions change
- [ ] HTTP endpoint returns catalog entries

---

### TASK 6: Report / Validation View

**Goal:** Timestamped log of all import/export operations with user-facing access.

#### 6.1 Create report store
**File:** `java/src/main/java/com/test/mtp/heater/report/ReportStore.java`

Ring buffer of the last 1000 entries. Each entry:
```java
public class ReportEntry {
    Instant timestamp;
    ReportLevel level;           // INFO, WARNING, ERROR
    String operation;            // "EXPORT_AML", "IMPORT_MTP", etc.
    String peaName;
    String message;
    Map<String, Object> details; // counts, file paths, etc.
}
```

Persist to `{dataDir}/mtp-reports.jsonl` (JSON lines) on every write; load on startup.

#### 6.2 Instrument exporters and importers
Every code path in `MtpExporter`, `MtpImporter`, `CaexWriter`, `CaexReader`, `MtpJsonWriter`, `MtpJsonReader` must call:
```java
context.getReportStore().log(ReportLevel.INFO, "EXPORT_AML", peaName, "Export successful",
    Map.of("services", serviceCount, "dataAssemblies", assemblyCount, "screens", screenCount));
```

Validation errors must log with `ReportLevel.WARNING` or `ERROR` but NOT throw — parsing should continue where possible.

#### 6.3 HTTP endpoint
**File:** `java/src/main/java/com/test/mtp/heater/report/ReportServlet.java`

GET `/system/mtp/reports` → JSON array of all entries (newest first)  
GET `/system/mtp/reports?pea={name}` → filter by PEA  
GET `/system/mtp/reports?download=true` → structured text download

#### 6.4 Perspective report view
Generate `samples/views/MtpReport.json` — a Perspective view with a table bound to the report endpoint.

#### Acceptance criteria
- [ ] Running export/import produces entries in `mtp-reports.jsonl`
- [ ] Endpoint returns the last N entries in descending order
- [ ] Validation warnings (e.g., missing PeaInformationLabel field) appear as WARNING entries

---

### TASK 7: Visual Object Positioning (Import Path)

**Goal:** Parse positioned visual objects from imported MTP files and render them in Perspective views with correct layering.

#### 7.1 Visual object model
**File:** `java/src/main/java/com/test/mtp/heater/model/VisualObject.java`

```java
public class VisualObject {
    public enum Type { PICTURE, STATIC_VISUAL, DYNAMIC_VISUAL, CONNECTION, TOPOLOGY_OBJECT }
    public enum ConnectionSubtype { PIPE, MEASUREMENT_LINE, FUNCTION_LINE }
    public enum TopologySubtype { JUNCTION, TERMINATION, SOURCE, SINK }

    private String name;
    private Type type;
    private ConnectionSubtype connectionSubtype;   // nullable
    private TopologySubtype topologySubtype;        // nullable
    private double x, y;                            // pixels
    private double width, height;
    private double rotation;                        // 0–360
    private int zIndex;                             // 1–6
    private String linkedDataAssembly;              // for DYNAMIC_VISUAL
    private String svgResource;                     // for STATIC_VISUAL with eCLASS graphic
}
```

#### 7.2 Naming convention parser
**File:** `java/src/main/java/com/test/mtp/heater/import_/VisualObjectNameParser.java`

```java
public static Type classifyFromName(String name) {
    // "Pipe_*" → CONNECTION/PIPE
    // "MesLine_*" → CONNECTION/MEASUREMENT_LINE
    // "FuncLine_*" → CONNECTION/FUNCTION_LINE
    // "Conn_*" → CONNECTION (generic)
    // "Junction_*" → TOPOLOGY_OBJECT/JUNCTION
    // "Termination_*" → TOPOLOGY_OBJECT/TERMINATION
    // "Source_*" → TOPOLOGY_OBJECT/SOURCE
    // "Sink_*" → TOPOLOGY_OBJECT/SINK
    // "TopObj_*" (and not one of the above) → TOPOLOGY_OBJECT (generic)
}
```

**IMPORTANT:** Match longer prefixes first — `TopObjJunction_*` would incorrectly match the `TopObj_*` prefix if Junction isn't checked first. Check `Junction_*` before `TopObj_*`.

#### 7.3 z-Index mapping
```java
public static int computeZIndex(Type type) {
    switch (type) {
        case CONNECTION:
            // Pipe=1, MeasurementLine=2, FunctionLine=4
        case TOPOLOGY_OBJECT:  return 3;
        case STATIC_VISUAL:    return 5;
        case DYNAMIC_VISUAL:   return 6;
        default:               return 0;
    }
}
```

#### 7.4 Update CaexReader
Parse `<InternalElement>` entries whose role is under `MTPHMIObjectSUCLib` into `VisualObject` instances. Extract `x`, `y`, `width`, `height`, `rotation` from AML `Attribute` elements.

#### 7.5 Extend PerspectiveViewBuilder
**File:** `java/src/main/java/com/test/mtp/heater/faceplate/PerspectiveViewBuilder.java`

Add a mode that renders a PEA's visual objects as absolutely-positioned Perspective components:
- Use `ia.container.coord` (Coordinate Container) as the root
- Each VisualObject → a child component with `position: {x, y, width, height, rotate: {angle: rotation}, zIndex: ...}`
- STATIC_VISUAL with SVG → `ia.display.svg`
- DYNAMIC_VISUAL → embed the faceplate for the linked data assembly
- CONNECTION → `ia.shapes.line` or `ia.shapes.polyline`
- TOPOLOGY_OBJECT → `ia.shapes.rectangle` or `ia.shapes.circle`

#### Acceptance criteria
- [ ] Parser correctly classifies all 9 naming conventions from the SIMATIC docs
- [ ] Incorrect-naming edge case (`TopObjJunction`) is handled per the SIMATIC warning (section 5.5.2.1.1.1)
- [ ] A sample MTP file with positioned visual objects renders as a Coordinate Container view

---

### TASK 8: eCLASS SVG Graphics Library

**Goal:** Bundled library of standardized plant symbols.

#### 8.1 Collect SVG assets
Place SVG files under `java/src/main/resources/eclass/`:
```
eclass/
├── 27-27-40-01_Blower.svg
├── 27-27-40-02_Pump.svg
├── 27-27-40-03_Compressor.svg
├── 36-01-01-01_Tank.svg
├── 36-01-01-02_Vessel.svg
├── 37-02-01-01_BallValve.svg
├── 37-02-01-02_GateValve.svg
├── 37-02-01-03_GlobeValve.svg
├── 27-02-01-01_Motor.svg
├── 27-14-01-01_Sensor.svg
└── ... (see eCLASS 12.0 reference for full list)
```

Source the SVGs from the eCLASS standard library or draw them following ISO 10628 P&ID symbols. **Do not download copyrighted SIMATIC symbols.**

#### 8.2 Symbol registry
**File:** `java/src/main/java/com/test/mtp/heater/graphics/EclassSymbolRegistry.java`

```java
public class EclassSymbolRegistry {
    private final Map<String, byte[]> symbols = new HashMap<>();

    public void loadFromResources() {
        // Scan classpath /eclass/*.svg, load into map
    }

    public byte[] getByEclassNumber(String number);   // "27-27-40-01"
    public byte[] getByName(String name);              // "Blower"
    public List<String> listAll();
}
```

#### 8.3 HTTP endpoint
GET `/system/mtp/graphics/{eclassNumber}.svg` → serves the SVG file with `Content-Type: image/svg+xml`.

#### 8.4 Use in Perspective views
When a `VisualObject` references an eCLASS number, the Perspective view builder emits:
```json
{
  "type": "ia.display.svg",
  "props": {
    "source": "/system/mtp/graphics/27-27-40-01.svg"
  },
  "position": { "x": 100, "y": 200, "width": 64, "height": 64 }
}
```

#### Acceptance criteria
- [ ] At least 10 SVG symbols bundled in the `.modl`
- [ ] HTTP endpoint serves SVGs correctly
- [ ] Sample view uses at least one eCLASS symbol

---

### TASK 9: WQC and OSLevel on All Active/Operation Elements

**Goal:** Ensure every appropriate data assembly has Write Quality Code and Operator Station Level attributes. (This is covered by Task 3 attribute templates; this task is the explicit verification step.)

#### Acceptance criteria
- [ ] Unit test iterates all `DataAssemblyType` values; for every Active or Operation element the attribute template contains an attribute named `WQC` with type `Byte`
- [ ] Unit test: every Operation element template contains `OSLevel` (Byte) and all Src* booleans

---

### TASK 10: Multilingual TagName/TagDescription

**Goal:** Support locale maps on data assembly attributes.

#### 10.1 Update attribute model
Replace `String name` with:
```java
private String reference;                          // default-language / identifier
private Map<String, String> localizedNames = new HashMap<>();         // locale → name
private Map<String, String> localizedDescriptions = new HashMap<>();  // locale → description
```

Add helpers `getName(Locale)`, `getDescription(Locale)` that fall back to reference language.

#### 10.2 AML export
Emit `<Attribute Name="MultiLanguageText">` child inside each attribute:
```xml
<Attribute Name="MultiLanguageText">
  <Value>
    <aml:MultiLanguageValue xml:lang="en">Temperature</aml:MultiLanguageValue>
    <aml:MultiLanguageValue xml:lang="de">Temperatur</aml:MultiLanguageValue>
  </Value>
</Attribute>
```

#### 10.3 Import
Parse multilingual values back into the locale map.

#### Acceptance criteria
- [ ] Sample has at least one data assembly with English + German names
- [ ] Round-trip preserves both locales

---

### TASK 11: Batch Import with Status Tracking

**Goal:** Accept a ZIP or directory of multiple `.mtp` files and import them with per-file status.

#### 11.1 Batch importer
**File:** `java/src/main/java/com/test/mtp/heater/import_/BatchMtpImporter.java`

```java
public class BatchImportResult {
    public List<FileResult> results = new ArrayList<>();
    public int totalFiles;
    public int successful;
    public int failed;
    public int duplicates;
}
public class FileResult {
    public String filename;
    public ImportStatus status;
    public String message;
    public List<String> warnings;
}
```

Method: `BatchImportResult importAll(List<File> files, ProgressCallback callback)`.  
Callback receives `(currentIndex, totalCount, currentFilename, status)` for progress updates.

#### 11.2 HTTP endpoint
POST `/system/mtp/import/batch` with multipart upload → streaming JSON response with per-file progress.

#### Acceptance criteria
- [ ] Batch import of 5+ files reports status per file
- [ ] Re-importing the same file marks it as DUPLICATE
- [ ] Malformed files produce IMPORT_FAILED, not exceptions

---

### TASK 12: Unit and Integration Tests

#### 12.1 Set up JUnit 5
Add to `pom.xml` dependencies:
```xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.10.0</version>
  <scope>test</scope>
</dependency>
```

#### 12.2 Required test classes
- `PeaInformationLabelTest` — JSON round-trip, validation
- `MtpArchiveReaderWriterTest` — create archive, read back, verify equal
- `DataAssemblyTemplateTest` — WQC/OSLevel presence checks
- `SemanticVersionTest` — parse, bump, compare
- `PeaCatalogTest` — register, duplicate detection, search
- `VisualObjectNameParserTest` — all 9 naming conventions + edge cases
- `ServiceModelRoundTripTest` — import → export → import
- `BatchImporterTest` — happy path + failure cases

#### 12.3 Run all tests
```bash
cd java && mvn test
```

#### Acceptance criteria
- [ ] All tests pass
- [ ] Code coverage (install jacoco plugin) ≥ 60% for model and export/import packages

---

## 3. Final Integration Checklist

After completing all tasks:

1. [ ] `./build_module.sh` produces a valid `.modl` file
2. [ ] `python3 generate_samples.py` regenerates all sample files without errors
3. [ ] `python3 verify_samples.py` passes all checks (update the verification script to cover new features)
4. [ ] `mvn test` — all unit tests pass
5. [ ] Install the `.modl` in a fresh Ignition 8.3.4 Gateway — module loads without errors
6. [ ] OPC-UA client (UA Expert) browses the full namespace including PeaInformationLabel and all new data assembly types
7. [ ] Perspective views render correctly in a browser
8. [ ] Export a PEA as `.mtp`, copy the file, re-import — catalog correctly detects duplicate
9. [ ] Report view shows all operations with correct timestamps and counts
10. [ ] Update `SIMATIC_MTP_Gap_Analysis.md` to mark completed gaps with ✅

---

## 4. Out-of-Scope (Do Not Implement)

- PLC program block generation (we consume MTP, we don't generate PLC code)
- TIA Portal integration (SIMATIC-specific)
- WinCC Unified HMI export (we target Ignition Perspective)
- STL programming language support
- LCFL library integration (Siemens-proprietary)

---

## 5. Reference Documents

- `SIMATIC_MTP_Gap_Analysis.md` — detailed gap analysis this instruction set is derived from
- `SIMATIC MTP Studio - TIA Portal Information System.pdf` — normative reference for feature behavior
- `docs/Complete System Workflow and Examples.pdf` — existing project workflow docs
- VDI/VDE/NAMUR 2658 Parts 1–4 — the MTP standard itself (purchase from VDI or reference via a member organization)

---

## 6. Handoff Notes for the Coding AI

- **Work incrementally.** Complete one task fully before starting the next. Run the build after every task.
- **Ask before skipping.** If a task is blocked (missing SVG assets, unclear spec), stop and report the blocker rather than implementing a workaround.
- **Preserve backward compatibility.** Existing sample files and existing importers must continue to work. The legacy data assembly types (`AnaCtrl`, `MonBinVlv`, `MonBinDrv`) are kept in the enum for this reason.
- **Follow the coding rules in section 1.**
- **Write tests alongside features, not at the end.**
- **Update the gap analysis document** (`SIMATIC_MTP_Gap_Analysis.md`) as tasks complete so progress is visible.

End of instructions.
