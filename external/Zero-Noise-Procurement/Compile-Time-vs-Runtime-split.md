# SYSTEM ARCHITECTURE BLUEPRINT: COMPUTE-OPTIMIZED MULTI-AGENT WORKFLOW

## 1. OBJECTIVE
Implement a multi-agent automation framework that splits complex, long-context workflow design (handled by an external Frontier LLM Agent) from local, low-latency task execution (handled by Oh-My-Pi Agent controlling local Small Language Models).

## 2. SYSTEM ROLES
*   **ARCHITECT AGENT (OpenAI Codex / Antigravity):** High-context, cloud-based planner. Responsible for analyzing the end-user goal, planning the pipeline logic, mapping dependencies, and generating a structured execution graph. Exits after Phase 1.
*   **LOCAL ORCHESTRATOR (Oh-My-Pi / OMP):** Low-latency, local execution engine. Responsible for reading the execution graph, managing local state, and routing discrete tasks to local SLMs via Python/Bash.
*   **LOCAL SLMs (Sub-Agents):** Hyper-specialized, local single-task models (e.g., Llama-3-8B for text, LLaVA for VL, dedicated local OCR engines).

## 3. CORE ARCHITECTURE & EXECUTION LIFECYCLE

### Phase 1: Compile-Time / Workflow Design (Codex/Antigravity)
1. User provides a high-level, complex automation request to the Architect Agent.
2. The Architect designs a deterministic Directed Acyclic Graph (DAG) for the workflow.
3. The Architect outputs this DAG into a standardized configuration file (`workflow.json`) in the local repository and terminates.

### Phase 2: Runtime / Local Execution (OMP)
1. OMP loads `workflow.json` locally.
2. OMP parses the nodes, execution order, and conditional branches.
3. OMP loops through the steps, executing local API/CLI calls to dispatch payloads to specialized local SLMs (OCR -> VL -> Text).
4. OMP manages memory/state between nodes locally without making external cloud LLM calls.

## 4. WORKFLOW SCHEMA SPECIFICATION (workflow.json)
The Architect Agent must output the workflow strictly following this JSON schema layout so OMP can parse it natively:

{
  "workflow_name": "string",
  "version": "1.0",
  "steps": [
    {
      "step_id": 1,
      "task_type": "ocr | vision_language | text_generation | file_io",
      "target_local_model": "string (e.g., 'tesseract', 'llava-phi3', 'llama3')",
      "input_source": "string (e.g., 'context.input_file' or 'step_1.output')",
      "prompt_template": "string",
      "dependencies": []
    }
  ]
}

## 5. PROMPT FOR IMPLEMENTATION STEP (Your Next Task)
Based on this blueprint:
1. Write the Python boilerplate or OMP-native routing script that reads the `workflow.json` schema.
2. Create an execution runner that loops through the steps, dynamically calling local models (via Ollama, LM Studio, or local binaries) based on the `target_local_model` field.
3. Include error handling for when a local SLM output fails validation, allowing OMP to retry the single node locally.
