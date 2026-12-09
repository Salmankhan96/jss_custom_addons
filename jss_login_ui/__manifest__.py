{
    'name': 'JSS Login UI',
    'version': '18.0.1.0.0',
    'category': 'Website',
    'summary': 'Corporate login page theme for Odoo 18',
    'description': 'Customizes the Odoo login page layout while preserving standard Odoo login functionality.',
    'depends': ['web'],
    'author': 'Salman Khan',
    'license': 'LGPL-3',

    'data': [
        'views/login_page.xml',
    ],

    'assets': {
        'web.assets_backend': [
            'jss_login_ui/static/src/js/title_patch.js',
            'jss_login_ui/static/src/css/global_form.css',
        ],

        'web.assets_frontend': [
            'jss_login_ui/static/src/css/index.css',
        ],
    },

    'installable': True,
    'application': False,
    'auto_install': False,
}