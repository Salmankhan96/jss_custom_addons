{
    'name': 'JSS User Access Management',
    'version': '18.0.1.0.0',
    'category': 'Administration',
    'summary': 'Centralized Form-wise User Access Management',
    'depends': [
        'base',
    ],

    'data': [
        'security/ir.model.access.csv',
        'views/user_access_views.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}