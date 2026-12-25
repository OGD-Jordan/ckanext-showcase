import ckan.plugins.toolkit as tk
import ckan.model as model
from ckan.common import _
from ckanext.showcase import utils
from sqlalchemy import or_

from ckanext.showcase.model import ShowcaseApprovalStatus
from ckanext.showcase.data.constants import *
import ckan.authz as authz

import logging
log = logging.getLogger(__name__)


def get_auth_functions():
    return {
        'ckanext_showcase_create': create,
        'ckanext_showcase_update': update,
        'ckanext_showcase_delete': delete,
        'ckanext_showcase_show': show,
        'ckanext_showcase_list': showcase_list,
        'ckanext_showcase_package_association_create': package_association_create,
        'ckanext_showcase_package_association_delete': package_association_delete,
        'ckanext_showcase_package_list': showcase_package_list,
        'ckanext_package_showcase_list': package_showcase_list,
        'ckanext_showcase_upload': showcase_upload,

        # Approval Workflow
        'ckanext_showcase_status_show': status_show,
        'ckanext_showcase_status_update': status_update,

        # core package_show must respect the showcase approval workflow (F-08)
        'package_show': package_show,
    }


def _is_user_the_creator(context, data_dict, key='id'):
    if authz.auth_not_logged_in(context): return False

    user = context.get('user')
    model = context['model']
    user_instance = model.User.get(user)

    package = model.Package.get(data_dict.get(key,''))
    result = bool(package and package.type == utils.DATASET_TYPE_NAME and package.creator_user_id == user_instance.id)
    return result


def _is_portal_admin(context):
    return authz.is_authorized_boolean('is_portal_admin', context)


def _can_submit_reuse(context):
    """Any registered (logged-in) end user can submit a Reuse case; it
    enters the approval workflow as pending and stays hidden until a
    portal admin approves it. Anonymous users are asked to log in."""
    return not authz.auth_not_logged_in(context)


def _can_manage_reuse(context, data_dict, key='id'):
    """A Reuse case can be edited (and its datasets managed) by its
    creator or a portal admin (sysadmins bypass auth as usual)."""
    return _is_portal_admin(context) \
        or _is_user_the_creator(context, data_dict or {}, key=key)


def create(context, data_dict):
    if _can_submit_reuse(context):
        return {'success': True}
    return {'success': False,
            'msg': _('User not authorized to submit a Reuse')}


def delete(context, data_dict):
    return {
        'success': False, 
        'msg': _('User not authorized to delete a submitted Reuse')
        }


def update(context, data_dict):
    if _can_manage_reuse(context, data_dict):
        return {'success': True}
    else:
        return {
            'success': False, 
            'msg': _('User not authorized to update this Reuse')
            }


@tk.auth_allow_anonymous_access
def show(context, data_dict):
    showcase_id = data_dict.get('id','')

    showcase = model.Package.get(showcase_id)
    showcase = showcase if showcase and showcase.type == utils.DATASET_TYPE_NAME else None

    if not showcase:
        return {'success': False, 'msg': _('Reuse does not exist')}

    showcase_id = showcase.id
    status_obj = ShowcaseApprovalStatus.get(showcase_id=showcase_id).as_dict() or ShowcaseApprovalStatus.update_status(showcase_id,'')

    if status_obj['status'] == ApprovalStatus.APPROVED.value \
                or _is_user_the_creator(context, data_dict) \
                or authz.is_authorized_boolean('is_portal_admin', context):
        return {'success': True}
    else:
        return {'success': False, 'msg': _('User not authorized to view this Reuse')}


@tk.chained_auth_function
@tk.auth_allow_anonymous_access
def package_show(next_auth, context, data_dict):
    '''Pending/rejected showcases are only visible to their creator and
    portal admins, also through the generic package_show API.'''
    pkg_id = data_dict.get('id') or ''
    package = context.get('package') or model.Package.get(pkg_id)
    if package is not None and package.type == utils.DATASET_TYPE_NAME:
        result = show(context, {**data_dict, 'id': package.id})
        if not result.get('success'):
            return result
    return next_auth(context, data_dict)


@tk.auth_allow_anonymous_access
def showcase_list(context, data_dict):
    '''All users can access a showcase list'''
    return {'success': True}


def package_association_create(context, data_dict):
    '''Create a package showcase association.

       Only portal admins or the showcase creator can create a
       package/showcase association.
    '''
    return {'success': _can_manage_reuse(context, data_dict, key='showcase_id')}


def package_association_delete(context, data_dict):
    '''Delete a package showcase association.

       Only portal admins or the showcase creator can delete a
       package/showcase association.
    '''
    return {'success': _can_manage_reuse(context, data_dict, key='showcase_id')}


@tk.auth_allow_anonymous_access
def showcase_package_list(context, data_dict):
    '''All users can access a showcase's package list'''
    showcase_id = data_dict.get('showcase_id', None)
    return authz.is_authorized(
            'ckanext_showcase_show',
            context, {**data_dict, "id":showcase_id}
            )


@tk.auth_allow_anonymous_access
def package_showcase_list(context, data_dict):
    '''All users can access a packages's showcase list'''
    return {'success': True}


def showcase_upload(context, data_dict):
    return {'success': _can_submit_reuse(context)}


def status_show(context, data_dict):
    print("Hello099", data_dict)
    showcase_id = data_dict.get('id','')
    showcase = tk.get_action('ckanext_showcase_show')(
        context, 
        {'id': data_dict['id']}
    )

    if not showcase:
        return {'success': False, 'msg': _('Reuse does not exist')}

    status_obj = ShowcaseApprovalStatus.get(showcase_id=showcase_id).as_dict() \
        or ShowcaseApprovalStatus.update_status(showcase_id,'')

    if status_obj['status'] == ApprovalStatus.APPROVED.value \
        or _is_user_the_creator(context, data_dict) \
        or authz.is_authorized_boolean('is_portal_admin', context):
        print("DEBUG1")
        return {'success': True}
    else:
        print("DEBUG2")
        return {'success': False, 'msg': _('User not authorized to view the status')}


def status_update(context, data_dict):
    if authz.is_authorized_boolean('is_portal_admin', context):
        return {'success': True}

    return {'success': False, 'msg': _('User not authorized to update Reuse status')}