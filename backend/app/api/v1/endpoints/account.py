"""
Account settings and integrations endpoint
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from github import Github, GithubException
from anthropic import Anthropic
import anthropic

from app.core.security import get_current_active_user
from app.db.base import get_db
from app.db.models import User
from app.schemas.user import (
    UserResponse,
    UserUpdate,
    GitHubIntegration,
    GitHubConnectionStatus,
    AnthropicIntegration,
    IntegrationTestResult,
)
from app.core.encryption import encrypt_token, decrypt_token

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current user profile"""
    return UserResponse(
        **current_user.__dict__,
        has_github_token=bool(current_user.github_token),
        has_anthropic_key=bool(current_user.anthropic_api_key),
    )


@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user profile"""
    from app.core.security import get_password_hash

    update_data = user_update.model_dump(exclude_unset=True)

    # Hash password if provided
    if "password" in update_data:
        update_data["hashed_password"] = get_password_hash(update_data.pop("password"))

    # Update user
    for field, value in update_data.items():
        setattr(current_user, field, value)

    await db.commit()
    await db.refresh(current_user)

    return UserResponse(
        **current_user.__dict__,
        has_github_token=bool(current_user.github_token),
        has_anthropic_key=bool(current_user.anthropic_api_key),
    )


@router.post("/github/connect", response_model=GitHubConnectionStatus)
async def connect_github(
    integration: GitHubIntegration,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Connect GitHub account with Personal Access Token.

    Required Token Permissions (Fine-grained PAT):
    - Repository access: Read-only access to code and metadata
    - Permissions:
      - Contents: Read-only (to read code files)
      - Metadata: Read-only (required by GitHub)

    Or Classic PAT with scope:
    - repo (read-only access to private repositories)
    - public_repo (if only accessing public repos)
    """
    test_result = None

    # Test connection if requested
    if integration.test_connection:
        try:
            gh = Github(integration.github_token)
            user = gh.get_user()

            # Test basic access
            username = user.login
            name = user.name
            scopes = None

            # Try to get token scopes (only works with classic tokens)
            try:
                # Make a request to see what scopes we have
                response = gh._Github__requester.requestJsonAndCheck(
                    "GET",
                    "/user"
                )
                scopes_header = response[2].get("x-oauth-scopes", "")
                scopes = [s.strip() for s in scopes_header.split(",") if s.strip()]
            except:
                # Fine-grained tokens don't have scopes header
                scopes = ["fine-grained"]

            # Test repository access
            repos = list(user.get_repos(type="all", sort="updated"))[:5]

            test_result = {
                "success": True,
                "message": f"Successfully connected to GitHub as {username}",
                "username": username,
                "name": name,
                "scopes": scopes,
                "accessible_repos": len(repos),
                "sample_repos": [repo.full_name for repo in repos[:3]],
            }

            # Encrypt and save token
            encrypted_token = encrypt_token(integration.github_token)
            current_user.github_token = encrypted_token
            current_user.github_username = username
            current_user.github_connected_at = datetime.utcnow()

            await db.commit()
            await db.refresh(current_user)

            return GitHubConnectionStatus(
                connected=True,
                username=username,
                connected_at=current_user.github_connected_at,
                scopes=scopes,
                repo_access="all" if "repo" in scopes else "public",
                test_result=test_result,
            )

        except GithubException as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"GitHub authentication failed: {str(e)}",
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to connect to GitHub: {str(e)}",
            )

    # Save without testing (not recommended)
    encrypted_token = encrypt_token(integration.github_token)
    current_user.github_token = encrypted_token
    current_user.github_connected_at = datetime.utcnow()

    await db.commit()
    await db.refresh(current_user)

    return GitHubConnectionStatus(
        connected=True,
        username=current_user.github_username,
        connected_at=current_user.github_connected_at,
    )


@router.get("/github/status", response_model=GitHubConnectionStatus)
async def get_github_connection_status(
    current_user: User = Depends(get_current_active_user),
):
    """Get GitHub connection status"""
    if not current_user.github_token:
        return GitHubConnectionStatus(connected=False)

    return GitHubConnectionStatus(
        connected=True,
        username=current_user.github_username,
        connected_at=current_user.github_connected_at,
    )


@router.post("/github/test", response_model=IntegrationTestResult)
async def test_github_connection(
    current_user: User = Depends(get_current_active_user),
):
    """Test existing GitHub connection"""
    if not current_user.github_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub not connected. Please connect your GitHub account first.",
        )

    try:
        decrypted_token = decrypt_token(current_user.github_token)
        gh = Github(decrypted_token)
        user = gh.get_user()

        repos = list(user.get_repos(type="all", sort="updated"))[:5]

        return IntegrationTestResult(
            success=True,
            message=f"GitHub connection is working. Access to {len(repos)} recent repositories.",
            details={
                "username": user.login,
                "name": user.name,
                "accessible_repos": len(repos),
                "sample_repos": [repo.full_name for repo in repos[:3]],
            },
        )
    except Exception as e:
        return IntegrationTestResult(
            success=False,
            message=f"GitHub connection test failed: {str(e)}",
        )


@router.delete("/github/disconnect")
async def disconnect_github(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Disconnect GitHub account"""
    current_user.github_token = None
    current_user.github_username = None
    current_user.github_connected_at = None

    await db.commit()

    return {"message": "GitHub account disconnected successfully"}


@router.post("/anthropic/connect", response_model=IntegrationTestResult)
async def connect_anthropic(
    integration: AnthropicIntegration,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Connect Anthropic API (optional - for personalized usage tracking).

    This is optional. If not provided, the system will use the global API key.
    """
    test_result = None

    # Test connection if requested
    if integration.test_connection:
        try:
            client = Anthropic(api_key=integration.api_key)

            # Test with a simple message
            message = client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=10,
                messages=[{"role": "user", "content": "Hi"}]
            )

            test_result = {
                "success": True,
                "message": "Successfully connected to Anthropic API",
                "model_used": "claude-3-haiku-20240307",
            }

        except anthropic.AuthenticationError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Anthropic API key",
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to connect to Anthropic: {str(e)}",
            )

    # Encrypt and save key
    encrypted_key = encrypt_token(integration.api_key)
    current_user.anthropic_api_key = encrypted_key

    await db.commit()
    await db.refresh(current_user)

    return IntegrationTestResult(
        success=True,
        message="Anthropic API key saved successfully",
        details=test_result,
    )


@router.delete("/anthropic/disconnect")
async def disconnect_anthropic(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Disconnect Anthropic API (will use global key instead)"""
    current_user.anthropic_api_key = None

    await db.commit()

    return {"message": "Anthropic API key removed. System will use global key."}
