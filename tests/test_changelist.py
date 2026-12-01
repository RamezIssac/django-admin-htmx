def test_changelist_renders(admin_client):
    """The test app's sales changelist answers 200."""
    assert admin_client.get("/admin/testapp/sales/").status_code == 200
