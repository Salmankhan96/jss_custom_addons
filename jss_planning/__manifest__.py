{
    'name': 'JSS Planning',
    'version': '18.0.1.0.0',
    'summary': 'JSS Planning Management',
    'author': 'Salman Khan',

    'depends': [
        'base',
        'contacts',
        'account',
        'product',
        'jss_maintenance',
        'hr'
    ],

    'data': [
    'security/ir.model.access.csv',

    # Actions and Views
    'views/res_partner_views.xml',
    'views/cabin_attached_list_views.xml',

    # Reports
    'report/report_action.xml',
    'report/attached_list_report.xml',

    # Menus (last)
    'views/menu.xml',
],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
