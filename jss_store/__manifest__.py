{
    'name': 'JSS Store',
    'version': '18.0.1.0.0',
    'summary': 'JSS Store Management',
    'author': 'Salman Khan',

    'depends': [
        'base',
        'mail',
        'jss_maintenance',
        'stock',
        'product',
    ],

    'data': [

        # Security
        'security/ir.model.access.csv',

        # Sequence
        'data/sequence.xml',

        # Report Templates
        'report/delivery_note_report.xml',
        'report/bin_card_report_templates.xml',
        'report/grn_note_report.xml',
        'report/requisition_material_issue_report.xml',

        # Report Actions (MUST LOAD BEFORE EMAIL TEMPLATE)
        'report/report_action.xml',

        # Email Templates
        'data/delivery_note_email_template.xml',

        # Views
        'views/bin_card_wizard_views.xml',
        'views/delivery_note.xml',
        'views/grn_receipt_views.xml',
        'views/menu.xml',
    ],

    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}