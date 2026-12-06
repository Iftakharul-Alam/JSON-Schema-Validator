"""JSON Schema Validator: offline Tkinter GUI and command-line batch validator."""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from jsonschema import Draft7Validator, Draft201909Validator, Draft202012Validator
from jsonschema.exceptions import SchemaError

DRAFTS = {"Draft 7": Draft7Validator, "2019-09": Draft201909Validator, "2020-12": Draft202012Validator}
SAMPLE_DATA = {"id": 1001, "name": "Radian Watch", "price": 299.99, "in_stock": True, "tags": ["watch", "men"], "specs": {"material": "stainless steel", "warranty_years": 2}}
SAMPLE_SCHEMA = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["id", "name", "price"], "properties": {"id": {"type": "integer", "minimum": 1}, "name": {"type": "string", "minLength": 2}, "price": {"type": "number", "minimum": 0}, "in_stock": {"type": "boolean"}, "tags": {"type": "array", "items": {"type": "string"}}, "specs": {"type": "object", "properties": {"material": {"type": "string"}, "warranty_years": {"type": "integer"}}}}}

def pointer(parts):
    return '/' + '/'.join(str(p).replace('~', '~0').replace('/', '~1') for p in parts) if parts else '/'

def validate_text(data_text, schema_text, draft="2020-12"):
    result = {"valid": False, "errors": [], "draft": draft, "checked_at": datetime.now(timezone.utc).isoformat()}
    try:
        data = json.loads(data_text)
    except json.JSONDecodeError as exc:
        result['errors'].append({"path": "/", "rule": "json-syntax", "message": f"Data JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"})
        return result
    try:
        schema = json.loads(schema_text)
    except json.JSONDecodeError as exc:
        result['errors'].append({"path": "/", "rule": "schema-syntax", "message": f"Schema JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"})
        return result
    cls = DRAFTS[draft]
    try:
        cls.check_schema(schema)
    except SchemaError as exc:
        result['errors'].append({"path": pointer(exc.path), "rule": "invalid-schema", "message": exc.message})
        return result
    # No remote $ref resolution: reject external references to ensure predictable offline behavior.
    def find_remote(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if k == '$ref' and isinstance(v, str) and not v.startswith('#'):
                    return v
                found = find_remote(v)
                if found: return found
        elif isinstance(value, list):
            for item in value:
                found = find_remote(item)
                if found: return found
        return None
    remote = find_remote(schema)
    if remote:
        result['errors'].append({"path": "/", "rule": "unsupported-reference", "message": f"External $ref is disabled for offline safety: {remote}"})
        return result
    try:
        errors = sorted(cls(schema).iter_errors(data), key=lambda e: (pointer(e.absolute_path), e.message))
        result['errors'] = [{"path": pointer(e.absolute_path), "rule": str(e.validator), "message": e.message} for e in errors]
    except Exception as exc:
        result['errors'].append({"path": "/", "rule": "validation-error", "message": str(exc)})
    result['valid'] = not result['errors']
    return result

def export_result(path, result):
    path = Path(path)
    if path.suffix.lower() == '.csv':
        with path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['path', 'rule', 'message'])
            writer.writeheader()
            writer.writerows(result['errors'])
    elif path.suffix.lower() == '.txt':
        lines = [f"Valid: {result['valid']}", f"Draft: {result['draft']}", f"Checked: {result['checked_at']}"]
        lines += [f"{e['path']} [{e['rule']}]: {e['message']}" for e in result['errors']]
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    else:
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('JSON Schema Validator — Python Automation')
        self.geometry('1160x780')
        self.minsize(800, 570)
        self.configure(bg='#edf3fa')
        self.last_result = None
        self.draft = tk.StringVar(value='2020-12')
        self.status = tk.StringVar(value='Ready — load a file or edit the sample data')
        self._build()
        self.load_sample()

    def _build(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names(): style.theme_use('clam')
        style.configure('TButton', padding=7)
        style.configure('Treeview', rowheight=26, font=('Arial', 10))
        header = tk.Frame(self, bg='#102544', pady=16)
        header.pack(fill='x')
        tk.Label(header, text='  { }  JSON Schema Validator', bg='#102544', fg='white', font=('Arial', 19, 'bold')).pack(side='left')
        tk.Label(header, text='Offline • Local validation  ', bg='#102544', fg='#a9c6e8', font=('Arial', 10)).pack(side='right')
        bar = ttk.Frame(self, padding=10)
        bar.pack(fill='x')
        for label, command in [('Load Sample', self.load_sample), ('Open JSON', lambda: self.open_file('data')), ('Open Schema', lambda: self.open_file('schema')), ('Save JSON', lambda: self.save_file('data')), ('Save Schema', lambda: self.save_file('schema')), ('Format Both', self.format_both)]:
            ttk.Button(bar, text=label, command=command).pack(side='left', padx=3)
        ttk.Label(bar, text='Draft:').pack(side='left', padx=(16, 4))
        ttk.Combobox(bar, textvariable=self.draft, values=list(DRAFTS), state='readonly', width=12).pack(side='left')
        pane = ttk.Panedwindow(self, orient='horizontal')
        pane.pack(fill='both', expand=True, padx=12, pady=(0, 8))
        for title, attr in [('JSON DATA', 'data_editor'), ('JSON SCHEMA', 'schema_editor')]:
            frame = ttk.LabelFrame(pane, text=title, padding=8)
            pane.add(frame, weight=1)
            editor = tk.Text(frame, wrap='none', undo=True, font=('Consolas', 11), bg='#f9fbff', fg='#152b48', insertbackground='#152b48')
            yscroll = ttk.Scrollbar(frame, orient='vertical', command=editor.yview)
            xscroll = ttk.Scrollbar(frame, orient='horizontal', command=editor.xview)
            editor.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
            editor.grid(row=0, column=0, sticky='nsew')
            yscroll.grid(row=0, column=1, sticky='ns')
            xscroll.grid(row=1, column=0, sticky='ew')
            frame.rowconfigure(0, weight=1)
            frame.columnconfigure(0, weight=1)
            setattr(self, attr, editor)
        actions = ttk.Frame(self, padding=(12, 0, 12, 8))
        actions.pack(fill='x')
        ttk.Button(actions, text='✓ Validate JSON', command=self.validate).pack(side='left', padx=3)
        ttk.Button(actions, text='Export Report', command=self.export).pack(side='left', padx=3)
        ttk.Button(actions, text='Batch Validate Folder', command=self.batch).pack(side='left', padx=3)
        ttk.Button(actions, text='Clear Results', command=self.clear_results).pack(side='left', padx=3)
        results = ttk.LabelFrame(self, text='VALIDATION RESULTS — double-click an error to view details', padding=8)
        results.pack(fill='both', expand=False, padx=12, pady=(0, 8))
        self.table = ttk.Treeview(results, columns=('path', 'rule', 'message'), show='headings', height=7)
        for name, width in [('path', 180), ('rule', 140), ('message', 700)]:
            self.table.heading(name, text=name.upper())
            self.table.column(name, width=width, stretch=name == 'message')
        self.table.pack(fill='both', expand=True)
        self.table.bind('<Double-1>', self.show_error)
        ttk.Label(self, textvariable=self.status, padding=(12, 6)).pack(fill='x')

    def get(self, editor): return editor.get('1.0', 'end-1c')
    def put(self, editor, value):
        editor.delete('1.0', 'end')
        editor.insert('1.0', value)
    def load_sample(self):
        self.put(self.data_editor, json.dumps(SAMPLE_DATA, indent=2))
        self.put(self.schema_editor, json.dumps(SAMPLE_SCHEMA, indent=2))
        self.clear_results()
        self.status.set('Sample JSON and matching schema loaded')
    def open_file(self, which):
        path = filedialog.askopenfilename(filetypes=[('JSON files', '*.json'), ('All files', '*.*')])
        if path:
            try:
                self.put(self.data_editor if which == 'data' else self.schema_editor, Path(path).read_text(encoding='utf-8-sig'))
                self.status.set(f'Opened {path}')
            except OSError as exc: messagebox.showerror('Open failed', str(exc))
    def save_file(self, which):
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON files', '*.json')])
        if path:
            try:
                Path(path).write_text(self.get(self.data_editor if which == 'data' else self.schema_editor), encoding='utf-8')
                self.status.set(f'Saved {path}')
            except OSError as exc: messagebox.showerror('Save failed', str(exc))
    def format_both(self):
        for editor in (self.data_editor, self.schema_editor):
            try: self.put(editor, json.dumps(json.loads(self.get(editor)), indent=2, ensure_ascii=False))
            except json.JSONDecodeError as exc:
                messagebox.showerror('Invalid JSON', f'Cannot format: {exc}')
                return
        self.status.set('Formatted JSON and schema')
    def clear_results(self):
        self.table.delete(*self.table.get_children())
        self.last_result = None
    def validate(self):
        self.clear_results()
        result = validate_text(self.get(self.data_editor), self.get(self.schema_editor), self.draft.get())
        self.last_result = result
        for e in result['errors']:
            self.table.insert('', 'end', values=(e['path'], e['rule'], e['message']))
        self.status.set('✓ VALID — JSON matches schema' if result['valid'] else f"✗ INVALID — {len(result['errors'])} issue(s) found")
    def show_error(self, _event):
        selected = self.table.selection()
        if selected:
            path, rule, msg = self.table.item(selected[0], 'values')
            messagebox.showinfo(f'{rule} at {path}', msg)
    def export(self):
        if not self.last_result:
            messagebox.showinfo('No report', 'Validate the JSON first.')
            return
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON report', '*.json'), ('CSV errors', '*.csv'), ('Text report', '*.txt')])
        if path:
            try:
                export_result(path, self.last_result)
                self.status.set(f'Report saved: {path}')
            except OSError as exc: messagebox.showerror('Export failed', str(exc))
    def batch(self):
        folder = filedialog.askdirectory(title='Select folder containing JSON documents')
        if not folder: return
        try:
            schema = self.get(self.schema_editor)
            files = sorted(Path(folder).glob('*.json'))
            if not files:
                messagebox.showinfo('No files', 'No .json files in the selected folder.')
                return
            output = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV report', '*.csv')])
            if not output: return
            with open(output, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['file', 'valid', 'error_count', 'errors'])
                for file in files:
                    result = validate_text(file.read_text(encoding='utf-8-sig'), schema, self.draft.get())
                    writer.writerow([str(file), result['valid'], len(result['errors']), ' | '.join(e['message'] for e in result['errors'])])
            self.status.set(f'Batch validated {len(files)} files; report: {output}')
            messagebox.showinfo('Batch complete', f'Validated {len(files)} files.\nSaved report: {output}')
        except (OSError, UnicodeError) as exc: messagebox.showerror('Batch failed', str(exc))

def main(argv=None):
    parser = argparse.ArgumentParser(description='JSON Schema Validator — GUI and CLI')
    parser.add_argument('--data', help='JSON data file')
    parser.add_argument('--schema', help='JSON Schema file')
    parser.add_argument('--draft', choices=list(DRAFTS), default='2020-12')
    parser.add_argument('--report', help='Optional .json/.csv/.txt output report')
    parser.add_argument('--batch', help='Folder of JSON files to validate; requires --schema')
    args = parser.parse_args(argv)
    if args.data or args.batch or args.schema:
        if not args.schema or not (args.data or args.batch) or (args.data and args.batch):
            parser.error('Provide --schema with exactly one of --data or --batch')
        try:
            schema = Path(args.schema).read_text(encoding='utf-8-sig')
            paths = sorted(Path(args.batch).glob('*.json')) if args.batch else [Path(args.data)]
            if not paths:
                print('No JSON files found.', file=sys.stderr)
                return 2
            results = []
            for path in paths:
                result = validate_text(path.read_text(encoding='utf-8-sig'), schema, args.draft)
                results.append((path, result))
                print(f"{'PASS' if result['valid'] else 'FAIL'} {path} — {len(result['errors'])} errors")
                for err in result['errors']:
                    print(f"  {err['path']} [{err['rule']}]: {err['message']}")
            if args.report:
                if len(results) == 1: export_result(args.report, results[0][1])
                else:
                    Path(args.report).write_text(json.dumps([{'file': str(p), **r} for p, r in results], indent=2), encoding='utf-8')
            return 0 if all(r['valid'] for _, r in results) else 1
        except (OSError, UnicodeError) as exc:
            print(f'File error: {exc}', file=sys.stderr)
            return 2
    App().mainloop()
    return 0

if __name__ == '__main__':
    sys.exit(main())
