# Desktop Automation Examples

Examples for automating desktop applications using VYOM's computer engine.

## Setup

```python
tools = {
    "desktop": ToolSpec(
        name="desktop",
        description="Preview text in isolated desktop editor",
        permission=ToolPermission.DESKTOP,
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        output_schema={"type": "object"},
    ),
    "file": ToolSpec(
        name="file",
        description="File operations",
        permission=ToolPermission.FILES,
        input_schema={"type": "object", "properties": {"path": {"type": "string"}, "operation": {"type": "string", "enum": ["read", "write"]}}},
        output_schema={"type": "object"},
    ),
]
```

## Text Preview in Editor

```python
# Preview markdown/text in isolated editor
plan = await agent.create_plan(
    objective="Preview markdown document in editor",
    source="# Report\n\n## Section 1\n\nContent here...",
    mode=ExecutionMode.COMPUTER_USE,
)

# Or explicit
graph = Graph(steps=[
    Step(id="preview", tool="desktop", input={"text": "# Report\n\nContent..."}),
])
```

## Form Filling

```python
graph = Graph(steps=[
    Step(id="launch", tool="desktop", description="Launch app",
         input={"action": "launch", "app": "notepad"}),
    Step(id="type", tool="desktop", needs=["launch"],
         input={"action": "type", "text": "Hello World"}),
    Step(id="save", tool="desktop", needs=["type"],
         input={"action": "hotkey", "keys": ["ctrl", "s"]}),
    Step(id="filename", tool="desktop", needs=["save"],
         input={"action": "type", "text": "document.txt"}),
    Step(id="confirm", tool="desktop", needs=["filename"],
         input={"action": "hotkey", "keys": ["enter"]}),
])
```

## Window Management

```python
graph = Graph(steps=[
    Step(id="list_windows", tool="desktop", input={"action": "list_windows"}),
    Step(id="focus", needs=["list_windows"],
         input={"action": "focus_window", "title": "Calculator"}),
    Step(id="resize", needs=["focus"],
         input={"action": "resize_window", "width": 800, "height": 600}),
    Step(id="move", needs=["resize"],
         input={"action": "move_window", "x": 100, "y": 100}),
])
```

## Screenshot & Analysis

```python
graph = Graph(steps=[
    Step(id="screenshot", tool="desktop", input={"action": "screenshot"}),
    Step(id="analyze", tool="transform", needs=["screenshot"],
         input={"script": "return {text: ocr(screenshot), elements: findElements(screenshot)}"}),
    Step(id="click_button", needs=["analyze"],
         input={"action": "click", "coords": "{{analyze.elements.submit_button.center}}"}),
])
```

## Spreadsheet Automation

```python
graph = Graph(steps=[
    Step(id="launch", tool="desktop", input={"action": "launch", "app": "libreoffice"}),
    Step(id="open_file", needs=["launch"],
         input={"action": "hotkey", "keys": ["ctrl", "o"]}),
    Step(id="select_file", needs=["open_file"],
         input={"action": "type", "text": "budget.ods\n"}),
    Step(id="navigate", needs=["select_file"],
         input={"action": "click", "coords": [100, 200]}),
    Step(id="edit_cell", needs=["navigate"],
         input={"action": "click", "coords": [200, 200]}),
    Step(id="edit_value", needs=["edit_cell"],
         input={"action": "type", "text": "1000"}),
    Step(id="save", needs=["edit_value"],
         input={"action": "hotkey", "keys": ["ctrl", "s"]}),
])
```

## Cross-App Workflow

```python
graph = Graph(steps=[
    Step(id="browser_data", tool="browser", description="Extract data from web",
         input={"action": "extract", "selector": ".data-table"}),
    Step(id="launch_excel", tool="desktop", input={"action": "launch", "app": "excel"}),
    Step(id="paste_data", needs=["browser_data"],
         input={"action": "paste", "data": "{{browser_data}}"}),
    Step(id="format", tool="desktop", needs=["paste"],
         input={"action": "format_range", "range": "A1:Z100", "format": "currency"}),
    Step(id="chart", needs=["format"],
         input={"action": "create_chart", "range": "A1:Z100", "type": "line"}),
    Step(id="save", needs=["chart"],
         input={"action": "hotkey", "keys": ["ctrl", "s"]}),
])
```

## Keyboard Shortcuts

```python
# Common shortcuts
hotkeys = {
    "copy": ["ctrl", "c"],
    "paste": ["ctrl", "v"],
    "cut": ["ctrl", "x"],
    "save": ["ctrl", "s"],
    "open": ["ctrl", "o"],
    "new": ["ctrl", "n"],
    "print": ["ctrl", "p"],
    "find": ["ctrl", "f"],
    "replace": ["ctrl", "h"],
    "undo": ["ctrl", "z"],
    "redo": ["ctrl", "y"],
    "select_all": ["ctrl", "a"],
    "bold": ["ctrl", "b"],
    "italic": ["ctrl", "i"],
    "underline": ["ctrl", "u"],
}

# Usage
graph = Graph(steps=[
    Step(id="select_all", tool="desktop", input={"action": "hotkey", "keys": hotkeys["select_all"]}),
    Step(id="copy", tool="desktop", needs=["select_all"], input={"action": "hotkey", "keys": hotkeys["copy"]}),
    Step(id="switch_app", needs=["copy"], input={"action": "focus_window", "title": "Notepad"}),
    Step(id="paste", needs=["switch_app"], input={"action": "hotkey", "keys": hotkeys["paste"]}),
])
```

## Image Recognition (Vision)

```python
graph = Graph(steps=[
    Step(id="screenshot", tool="desktop", input={"action": "screenshot"}),
    Step(id="find_button", needs=["screenshot"],
         input={"action": "find_image", "template": "button_submit.png"}),
    Step(id="click_button", needs=["find_button"],
         input={"action": "click", "coords": "{{find_button.center}}"}),
])
```

## Clipboard Operations

```python
graph = Graph(steps=[
    Step(id="copy", tool="desktop", input={"action": "copy"}),
    Step(id="get_clipboard", needs=["copy"],
         input={"action": "get_clipboard"}),
    Step(id="process", needs=["get_clipboard"],
         input={"script": "return {processed: clipboard.toUpperCase()}"}),
    Step(id="set_clipboard", needs=["process"],
         input={"action": "set_clipboard", "text": "{{processed}}"}),
    Step(id="paste", needs=["set_clipboard"],
         input={"action": "paste"}),
])
```

## File Drag & Drop

```python
graph = Graph(steps=[
    Step(id="file_explorer", tool="desktop", input={"action": "launch", "app": "explorer"}),
    Step(id="navigate", needs=["file_explorer"],
         input={"action": "navigate", "path": "C:\\Documents"}),
    Step(id="drag_file", needs=["navigate"],
         input={"action": "drag", "from": [100, 200], "to": [500, 300]}),
    Step(id="drop_file", needs=["drag_file"],
         input={"action": "drop"}),
])
```

## Window Arrangement

```python
graph = Graph(steps=[
    Step(id="arrange", tool="desktop", input={"action": "arrange_windows", "layout": "side_by_side"}),
    # layouts: side_by_side, stacked, grid, cascade, maximize_all
])
```

## Virtual Desktop (Linux/Windows)

```python
graph = Graph(steps=[
    Step(id="new_desktop", tool="desktop", input={"action": "virtual_desktop", "action": "create"}),
    Step(id="switch_desktop", needs=["new_desktop"],
         input={"action": "virtual_desktop", "action": "switch", "index": 1}),
    Step(id="move_window", needs=["switch_desktop"],
         input={"action": "move_window_to_desktop", "window_title": "Browser", "desktop": 1}),
])
```

## Accessibility Automation

```python
graph = Graph(steps=[
    Step(id="get_a11y", tool="desktop", input={"action": "get_accessibility_tree"}),
    Step(id="find_button", needs=["get_a11y"],
         input={"action": "find_by_role", "role": "button", "name": "Submit"}),
    Step(id="click_accessible", needs=["find_button"],
         input={"action": "click_accessible", "element_id": "{{find_button.element_id}}"}),
])
```

## Error Handling

```python
graph = Graph(steps=[
    Step(id="launch", tool="desktop", input={"action": "launch", "app": "notepad"},
         max_retries=3, retry_on_failure=True),
    Step(id="type", tool="desktop", needs=["launch"],
         input={"action": "type", "text": "Hello"},
         on_error={"action": "retry", "max_retries": 2}),
    Step(id="save", needs=["type"],
         input={"action": "hotkey", "keys": ["ctrl", "s"]},
         on_error={"action": "fallback", "fallback_step": "save_as"}),
    Step(id="save_as", tool="desktop", 
         input={"action": "save_as", "path": "fallback_{{timestamp}}.txt"}),
])
```

## Platform-Specific Notes

### Linux (X11/Wayland)
- Uses xdotool/ydotool for input simulation
- AT-SPI2 for accessibility
- grim/scrot for screenshots

### Windows
- Uses pyautogui/win32api for input
- UI Automation for accessibility
- mss for screenshots

### macOS
- Uses Quartz/CoreGraphics for input
- AX API for accessibility
- screencapture for screenshots

## Best Practices

1. **Use accessibility APIs** when possible - more reliable than coordinates
2. **Wait for elements** - Use wait actions before interacting
3. **Handle dynamic content** - Retry with backoff
4. **Use relative coordinates** - Relative to window, not screen
5. **Clean up** - Close apps, release resources
6. **Test on target OS** - Behavior varies by platform