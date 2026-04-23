import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.asyncio


class TestRateLimiter:
    async def test_not_rate_limited_when_below_max(self):
        with patch("app.services.rate_limiter.get_redis") as mock_get_redis:
            redis = MagicMock()
            redis.get = AsyncMock(return_value="2")
            mock_get_redis.return_value = redis

            from app.services.rate_limiter import is_rate_limited
            result = await is_rate_limited("user1")
            assert result is False

    async def test_rate_limited_when_at_max(self):
        with patch("app.services.rate_limiter.get_redis") as mock_get_redis:
            redis = MagicMock()
            redis.get = AsyncMock(return_value="3")
            mock_get_redis.return_value = redis

            from app.services.rate_limiter import is_rate_limited
            result = await is_rate_limited("user1")
            assert result is True

