# COMSOL Model Inventory

Find missing outputs and duplicate model files before you archive a batch of COMSOL simulations. This Python tool scans local folders and writes CSV reports with a JSON summary. It runs without COMSOL or any third-party packages.

![Synthetic run showing a present output, a missing output, an empty output and two files with matching hashes](docs/demo.svg)

The two inputs called **sample.mph** contain different data. Only the first matches **renamed.mph**. The demo displays the first 12 characters of each matching SHA-256 digest. The CSV stores all 64.

## Try the demo

Use Python 3.11 or later. Run this command from the repository root.

~~~sh
python examples/demo.py
~~~

The demo creates text placeholders in a temporary directory and removes that directory on exit. It needs no real model files.

## Scan a folder

Choose a new report directory outside the folder being scanned. For example, in PowerShell run

~~~powershell
python inventory.py "D:\Models" --out "D:\Reports\scan-01"
~~~

Add **--hash** to compare contents. This reads every nonempty model with a size shared by another model. For large files, wait until the solver has stopped writing.

~~~powershell
python inventory.py "D:\Models" --out "D:\Reports\scan-02" --hash
~~~

Use **--shallow** to scan only the top level. The default scan includes subfolders.

## How it works

~~~mermaid
flowchart TD
    A[Scan file metadata] --> B[Identify MPH files]
    B --> C[Pair inputs with expected outputs]
    B --> D[Group filenames]
    B --> E{Hash requested?}
    E -->|Yes| F[Hash nonempty models of equal size]
    E -->|No| G[Write reports]
    C --> G
    D --> G
    F --> G
~~~

For **series/blank/example.mph**, the scanner looks for **series/example_finished.mph**. Start the scan above the blank directory so both paths are visible. Models using other conventions still appear in the inventory.

Start with **summary.json** and review **issues.csv**. Then open **pairs.csv** to check which inputs have an output. A present output means a nonempty file exists. A single file may contain multiple parameter cases. The scanner cannot confirm convergence or sweep completeness.

[Report columns, exit codes and limitations](docs/reports.md)

## Privacy

The scanner runs locally and never moves or deletes models. Reports contain relative filenames that can reveal research details. Keep reports outside the repository. Git tracks only the project files listed in the allowlist by default. Review changes before committing, especially edits to existing files.

## Tests

~~~sh
python -m unittest discover -s tests -v
~~~

The tests use synthetic files. The included GitHub Actions workflow runs the tests and demo on Windows and Linux.
