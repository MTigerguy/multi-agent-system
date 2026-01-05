# Closing Manager

A desktop application for managing real estate closing documents. Automatically splits PDF closing packets by page size (letter vs legal) to simplify printing.

## Features

- **Auto File Numbering**: Generates sequential file numbers (2025-001, 2025-002, etc.)
- **PDF Page Size Splitting**: Automatically separates letter (8.5x11) and legal (8.5x14) pages
- **Auto Data Extraction**: Extracts borrower name, property address, loan amount, lender, and closing date from Closing Disclosure or Note documents
- **Cover Sheet Generation**: Creates a professional one-page summary PDF with extracted loan details and page counts
- **Auto-Updating CSV Log**: Maintains a `closings_log.csv` file that updates automatically with all closing data and workflow timestamps
- **Workflow Tracking**: Track progress with checkboxes for Printed, Signed, Scanned, and Approved steps
- **Auto-Resolution**: Closings automatically move to Resolved when all workflow steps are complete
- **Active/Resolved Tabs**: Separate views for in-progress and completed closings
- **Calendar View**: Visual calendar showing closings by date with blue highlighting
- **Outlook Integration**: Export closings as ICS files to add to Outlook calendar
- **Page Count Tracking**: See total, letter, legal, and other page counts at a glance
- **Quick Access**: Double-click any closing to open its folder

## Installation

1. Navigate to the closing_manager directory:
   ```
   cd C:\Users\mabro\OneDrive\Documents\Agentdev\agents\closing_manager
   ```

2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Run the application:
   ```
   python main.py
   ```

## Desktop Shortcut

To create a desktop shortcut for easy access:

1. Navigate to the closing_manager folder
2. Double-click `Create Desktop Shortcut.bat`
3. A "Closing Manager" shortcut will appear on your desktop

**Alternative method:**
- Right-click `run_hidden.vbs` and select "Create shortcut"
- Move the shortcut to your desktop
- Rename it to "Closing Manager"

**Note:** `run_hidden.vbs` launches the app without a console window. Use `run.bat` if you need to see console output for debugging.

## Usage

### Processing a New Closing

1. Go to the "New Closing" tab
2. Select a PDF from the downloads list (double-click) or browse for one
3. Enter the client name (required)
4. Optionally fill in property address, closing date, status, and notes
5. Click "Process Closing"

The application will:
- Create a new file number (e.g., 2025-001)
- Create a folder: `MAB law/Closings/2025-001_Smith/`
- Copy the original PDF
- Create separate PDFs for letter and legal pages
- Generate a cover sheet with extracted loan details

### Workflow Tracking

The **Active** tab shows all in-progress closings with workflow checkboxes:

1. **Printed** - Check when documents are printed
2. **Signed** - Check when borrower has signed
3. **Scanned** - Check when signed documents are scanned
4. **Approved** - Check when closing is approved/complete

**Timestamps**: Hover over any checkbox to see when it was completed.

**Auto-Resolution**: When all four checkboxes are checked, the closing automatically moves to the **Resolved** tab.

**Reactivate**: You can move a resolved closing back to Active using the "Reactivate" button.

### Calendar View

The **Calendar** tab provides a visual overview of your closings:

1. **Blue highlighted dates** indicate days with scheduled closings
2. Click any date to see closings scheduled for that day
3. Double-click a closing to open its folder
4. Use the **Edit** button to modify closing details
5. Use **Export to Outlook (.ics)** to create a calendar event

### Outlook Integration

You can export any closing to your Outlook calendar:

**From New Closing tab:**
- After processing a new closing, click "📅 Add to Outlook Calendar"
- Choose where to save the .ics file
- Click Yes to open it in Outlook immediately

**From Calendar tab:**
- Select a closing from the list
- Click "Export to Outlook (.ics)"
- The ICS file includes:
  - Closing date as an all-day event
  - Property address as location
  - File number, client, lender, and loan amount in description
  - 1-day reminder before the closing

### CSV Log

A `closings_log.csv` file is automatically maintained in your Closings folder (`MAB law/Closings/closings_log.csv`). It updates whenever:
- A new closing is created
- A workflow checkbox is checked/unchecked
- A closing is resolved or reactivated

**CSV Columns:**
| Column | Description |
|--------|-------------|
| File Number | Unique identifier (e.g., 2025-001) |
| Borrower | Client/borrower name |
| Lender | Lender name (extracted from documents) |
| Loan Amount | Loan amount (extracted from documents) |
| Property Address | Property address |
| Date Created | When the closing was added |
| Closing Date | Scheduled closing date |
| Status | Current status (Active/Resolved) |
| Total Pages | Total pages in the packet |
| Printed | Date printed |
| Signed | Date signed |
| Scanned | Date scanned |
| Approved | Date approved |
| Resolved | Date all steps completed |

You can open this CSV in Excel for reporting, filtering, or analysis.

### Viewing Closings

- Use the **Active** tab to see in-progress closings with workflow checkboxes
- Use the **Resolved** tab to see completed closings with completion timestamps
- Filter by year using the dropdown
- **Search**: Type in the search bar to filter by file #, client name, address, or lender
- Double-click any row to open the folder
- Click the ✎ button to edit closing details
- Click the 📁 button to open the folder
- Click "Refresh" to reload the list

### Editing Closings

Click the ✎ (edit) button on any closing to modify:
- Client name
- Property address
- Closing date
- Lender
- Loan amount
- Status
- Notes

Changes are automatically saved to the database and CSV log.

## File Structure

```
MAB law/
└── Closings/
    ├── 2025-001_Smith/
    │   ├── 2025-001_Smith_Original.pdf
    │   ├── 2025-001_Smith_Letter.pdf
    │   ├── 2025-001_Smith_Legal.pdf
    │   └── 2025-001_Smith_CoverSheet.pdf
    └── 2025-002_Johnson/
        └── ...
```

## Configuration

Edit `config.yaml` to customize:
- Closings folder location
- Downloads folder location
- Page size tolerances
- Status options

## Database

Closing records are stored in `data/closings.db` (SQLite). The database tracks:
- File number
- Client name
- Property address
- Closing date
- Status (Active, Pending Docs, Scheduled, Closed, Cancelled, Resolved)
- Date added
- Page counts (total, letter, legal, other)
- Lender name
- Loan amount
- Workflow timestamps (printed_at, signed_at, scanned_at, approved_at, resolved_at)
- Notes
- Folder path

## Troubleshooting

**Application won't start**
- Make sure PyQt6 is installed: `pip install PyQt6`
- Check `data/closing_manager.log` for errors

**PDF splitting issues**
- Some scanned PDFs have non-standard page sizes
- Adjust tolerance in `config.yaml` if pages are misclassified

**Files not appearing in downloads list**
- Check that the downloads folder path is correct in `config.yaml`
- Click "Refresh" to reload the list
