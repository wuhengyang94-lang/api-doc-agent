"""Sample Flask application for testing the API doc agent."""

# Simulated Flask app structure
# The AST parser detects @app.route() and @bp.route() patterns

# @app.route("/posts", methods=["GET"])
def list_posts():
    """Get a list of all blog posts."""
    pass


# @app.route("/posts", methods=["POST"])
def create_post():
    """Create a new blog post.

    Returns:
        201 on success with the created post object.
    """
    pass


# @app.route("/posts/<int:post_id>", methods=["GET"])
def get_post(post_id):
    """Get a single blog post by ID.

    Args:
        post_id: The numeric ID of the post.

    Returns:
        The post object.

    Raises:
        NotFound: If the post does not exist.
    """
    pass


# @app.route("/posts/<int:post_id>", methods=["PUT"])
def update_post(post_id):
    """Update an existing blog post."""
    pass


# @app.route("/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    """Delete a blog post."""
    pass


# @app.route("/posts/<int:post_id>/comments", methods=["GET"])
def list_comments(post_id):
    """List all comments on a post."""
    pass
