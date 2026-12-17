{
    'name': 'JSS Maintenance',
    'version': '18.0.1.0.0',
    'summary': 'JSS Maintenance Management',
    'author': 'Salman Khan',
    'depends': ['base','mail','l10n_in','stock','product',],
    'data': [
        # Security
        'security/ir.model.access.csv',
        'security/users_role.xml',
        'security/ir_rule.xml',

        # Data
        'data/sequence.xml',

        # Wizard
        'wizard/work_order_scrap_wizard_views.xml',
        'wizard/work_order_return_wizard_views.xml',
        'wizard/material_issue_wizard_views.xml',

        # Views
        'views/dgca_form1_views.xml',
        'views/jss_work_order_views.xml',
        'views/requisition_slip_views.xml',
        'views/part_cmm_ref_views.xml',
        'views/serial_master_views.xml',
        'views/product_template_ext.xml',
        'views/condition_master.xml',
        'views/shop_report_views.xml',
        'views/menu.xml',

        # Reports
        'report/all_report_action.xml',
        'report/work_order_report.xml',
        'report/ca_form1_report.xml',
        'report/shop_report_template.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'jss_maintenance/static/src/xml/form_status_indicator.xml',
            'jss_maintenance/static/src/css/form_status_indicator.css',
        ],
    },
    "installable": True,
    "application": True,
    "license": "LGPL-3",
}
