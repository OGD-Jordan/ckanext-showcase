# -*- coding: utf-8 -*-

import os
import sys
import logging
from collections import OrderedDict

import ckan.plugins as plugins
import ckan.plugins.toolkit as tk
import ckan.lib.plugins as lib_plugins
import ckan.lib.helpers as h
from flask import has_request_context


from ckanext.showcase import cli
from ckanext.showcase import utils
from ckanext.showcase import views
from ckanext.showcase.logic import auth, action

import ckanext.showcase.logic.schema as showcase_schema
import ckanext.showcase.logic.helpers as showcase_helpers
from ckan.common import request
from ckan.lib.plugins import DefaultTranslation
from ckanext.showcase.model import ShowcasePackageAssociation

_ = tk._

log = logging.getLogger(__name__)

DATASET_TYPE_NAME = utils.DATASET_TYPE_NAME


class ShowcasePlugin(plugins.SingletonPlugin, lib_plugins.DefaultDatasetForm, DefaultTranslation):
    plugins.implements(plugins.ITranslation, inherit=True)
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IDatasetForm)
    plugins.implements(plugins.IFacets, inherit=True)
    plugins.implements(plugins.IAuthFunctions)
    plugins.implements(plugins.IActions)
    plugins.implements(plugins.IPackageController, inherit=True)
    plugins.implements(plugins.ITemplateHelpers)
    plugins.implements(plugins.IBlueprint)
    plugins.implements(plugins.IClick)


    # IBlueprint

    def get_blueprint(self):
        return views.get_blueprints()


    # IClick

    def get_commands(self):
        return cli.get_commands()


    # IConfigurer

    def update_config(self, config):
        tk.add_template_directory(config, 'templates')
        tk.add_public_directory(config, 'public')
        tk.add_resource('assets', 'showcase')


    # IDatasetForm

    def package_types(self):
        return [DATASET_TYPE_NAME]

    def is_fallback(self):
        return False

    def search_template(self):
        return 'showcase/search.html'

    def new_template(self):
        return 'showcase/new.html'

    def read_template(self):
        return 'showcase/read.html'

    def edit_template(self):
        return 'showcase/edit.html'

    def package_form(self):
        return 'showcase/new_package_form.html'

    def create_package_schema(self):
        return showcase_schema.showcase_create_schema()

    def update_package_schema(self):
        return showcase_schema.showcase_update_schema()

    def show_package_schema(self):
        return showcase_schema.showcase_show_schema()


    # ITemplateHelpers

    def get_helpers(self):
        return showcase_helpers.get_helpers()


    # IFacets

    def dataset_facets(self, facets_dict, package_type):
        '''Only show tags for Showcase search list.'''
        if package_type != DATASET_TYPE_NAME:
            return facets_dict
        return OrderedDict(
            # {'tags': _('Tags')}
            )


    # IAuthFunctions

    def get_auth_functions(self):
        return auth.get_auth_functions()


    # IActions

    def get_actions(self):
        return action.get_actions()

    # IPackageController

    def _add_to_pkg_dict(self, context, pkg_dict):
        '''Add key/values to pkg_dict and return it.'''

        if pkg_dict['type'] == 'dataset':
            pkg_dict['num_approved_reuses'] = len(ShowcasePackageAssociation\
                    .get_showcase_ids_for_package(pkg_dict.get('id')))


        if pkg_dict['type'] != DATASET_TYPE_NAME:
            return pkg_dict

        # Add a display url for the Showcase image to the pkg dict so template
        # has access to it.
        image_url = pkg_dict.get('image_url')
        pkg_dict['image_display_url'] = image_url
        if image_url and not image_url.startswith('http'):
            pkg_dict['image_url'] = image_url
            pkg_dict['image_display_url'] = \
                h.url_for_static('uploads/{0}/{1}'
                                 .format(DATASET_TYPE_NAME,
                                         pkg_dict.get('image_url')),
                                 qualified=True)

        # Add dataset count
        pkg_dict['num_datasets'] = len(
            ShowcasePackageAssociation.get_package_ids_for_showcase(
                pkg_dict['id'])
                )

        # ADD EXTRAS TEMP SOLUTION
        for extra in pkg_dict.get('extras', {}):
            pkg_dict[extra['key']] = extra['value']

        # Rendered notes
        if showcase_helpers.showcase_get_wysiwyg_editor() == 'ckeditor':
            pkg_dict['showcase_notes_formatted'] = pkg_dict['notes']
            pkg_dict['showcase_notes_formatted_ar'] = pkg_dict.get('notes_ar','')
        else:
            pkg_dict['showcase_notes_formatted'] = \
                h.render_markdown(pkg_dict['notes'])
            pkg_dict['showcase_notes_formatted_ar'] = \
                h.render_markdown(pkg_dict.get('notes_ar',''))



        current_lang = h.lang() if has_request_context() else 'en'
        if current_lang == 'ar':
            display_title = pkg_dict.get('title_ar', '') or pkg_dict.get('title', '') or pkg_dict.get('name', '')
            display_notes = pkg_dict.get('notes_ar', '') or pkg_dict.get('notes', '')
            display_notes_formatted = pkg_dict.get('showcase_notes_formatted_ar', '') or pkg_dict.get('showcase_notes_formatted', '')
        else:
            display_title = pkg_dict.get('title', '') or  pkg_dict.get('name', '')
            display_notes = pkg_dict.get('notes', '')
            display_notes_formatted = pkg_dict.get('showcase_notes_formatted', '')

        pkg_dict['display_title'] = display_title
        pkg_dict['display_notes'] = display_notes
        pkg_dict['display_notes_formatted'] = display_notes_formatted

        return pkg_dict


    # CKAN >= 2.10
    def after_dataset_show(self, context, pkg_dict):
        '''Modify package_show pkg_dict.'''
        pkg_dict = self._add_to_pkg_dict(context, pkg_dict)
        if pkg_dict \
                    and pkg_dict['type'] == 'dataset' \
                    and pkg_dict.get('id') \
                    and context.get('use_cache', True)== False \
                    and context.get('ignore_auth', False) \
                    and context.get('validate', True) == False:
            
            extras = pkg_dict.get('extras',[])
            extras = [extra for extra in extras if extra.get('key') != 'num_approved_reuses']
            extras.append({
                'id': 'showcase-num_approved_reuses',
                'package_id': pkg_dict['id'],
                'key': 'num_approved_reuses',
                'value': pkg_dict['num_approved_reuses'],
                'state': 'active',
            })
            pkg_dict['extras'] = extras


    def before_dataset_view(self, pkg_dict):
        '''Modify pkg_dict that is sent to templates.'''
        context = {'user': tk.g.user or tk.g.author}

        return self._add_to_pkg_dict(context, pkg_dict)


    def before_dataset_index(self, pkg_dict):
        if pkg_dict['type'] == 'dataset':
            pkg_dict['num_approved_reuses'] = len(ShowcasePackageAssociation\
                    .get_showcase_ids_for_package(pkg_dict.get('id')))

        return pkg_dict



    def before_dataset_search(self, search_params):
        '''
        Unless the query is already being filtered by this dataset_type
        (either positively, or negatively), exclude datasets of type
        `showcase`.
        '''
        fq = search_params.get('fq', '')
        filter = 'dataset_type:{0}'.format(DATASET_TYPE_NAME)
        if filter not in fq:
            search_params.update({'fq': fq + " -" + filter})
        
        approved_ids = utils.get_approved_showcase_ids()

        if "+" + filter in fq:
            if approved_ids:
                q = 'id:(' + ' OR '.join(['{0}'.format(x) for x in approved_ids]) + ')'
            else:
                q = 'id:(none)'
                
            applied_query = search_params.get('q')
            if applied_query:   q+=(' AND ' + applied_query)

            search_params.update({'q':q})

        # Whatever the fq/q look like (e.g. "dataset_type:showcase" without
        # the leading "+"), never return showcases that are not approved
        # (F-08). Added as a separate Solr filter so it cannot be bypassed by
        # the shape of the user-supplied query.
        if approved_ids:
            approved_q = ' OR '.join('"{0}"'.format(x) for x in approved_ids)
            not_approved = '-(dataset_type:{0} AND -id:({1}))'.format(
                DATASET_TYPE_NAME, approved_q)
        else:
            not_approved = '-dataset_type:{0}'.format(DATASET_TYPE_NAME)
        search_params['fq_list'] = list(
            search_params.get('fq_list') or []) + [not_approved]

        return search_params


    # CKAN < 2.10 (Remove when dropping support for 2.9)
    def after_show(self, context, pkg_dict):
        '''Modify package_show pkg_dict.'''
        pkg_dict = self.after_dataset_show(context, pkg_dict)


    def before_view(self, pkg_dict):
        '''Modify pkg_dict that is sent to templates.'''
        return self.before_dataset_view(pkg_dict)


    def before_search(self, search_params):
        '''
        Unless the query is already being filtered by this dataset_type
        (either positively, or negatively), exclude datasets of type
        `showcase`.
        '''
        return self.before_dataset_search(search_params)


    # ITranslation
    def i18n_directory(self):
        '''Change the directory of the *.mo translation files

        The default implementation assumes the plugin is
        ckanext/myplugin/plugin.py and the translations are stored in
        i18n/
        '''
        # assume plugin is called ckanext.<myplugin>.<...>.PluginClass
        extension_module_name = '.'.join(self.__module__.split('.')[0:2])
        module = sys.modules[extension_module_name]
        return os.path.join(os.path.dirname(module.__file__), 'i18n')


    def i18n_locales(self):
        '''Change the list of locales that this plugin handles

        By default the will assume any directory in subdirectory in the
        directory defined by self.directory() is a locale handled by this
        plugin
        '''
        directory = self.i18n_directory()
        return [d for
                d in os.listdir(directory)
                if os.path.isdir(os.path.join(directory, d))]


    def i18n_domain(self):
        '''Change the gettext domain handled by this plugin

        This implementation assumes the gettext domain is
        ckanext-{extension name}, hence your pot, po and mo files should be
        named ckanext-{extension name}.mo'''
        return 'ckanext-{name}'.format(name=self.name)

