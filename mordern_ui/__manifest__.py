{
    'name': 'Mordern Style UI',
    'version': '18.0.1.0',
    'category': 'Theme',
    'summary': 'Modern Style UI for Odoo 17',
    'author': 'Salman Khan',
    'depends': ['web'],

    'assets': {
        'web.assets_backend': [
            'mordern_ui/static/src/scss/mordern_ui.scss',
        ],
    },

    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}