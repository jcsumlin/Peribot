import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from cogs.utils.DailyGames import DailyGamesModel
from cogs.utils.dailygame_parser import parse_game_message
from create_databases import DailyGameResults


class DailyGamesTests(unittest.IsolatedAsyncioTestCase):
    def test_krillion_share(self):
        grid = "🏮🦑🦑🦑🐟🦑🦑"
        result = parse_game_message(f"Krillion #168 🦐\n415\n\n{grid}")
        self.assertEqual((result.game_key, result.number, result.grid), ("krillion", 168, grid))
        self.assertEqual((result.score_label, result.score_display), ("Score", "415"))
        self.assertEqual(parse_game_message("Krillion #169 shrimp\n0").attempts, 0)
        self.assertIsNone(parse_game_message("Krillion #168 🦐\n415 guesses"))

    def test_krillion_mixed_emoji_names(self):
        result = parse_game_message(
            "Krillion #168 shrimp\n175\n\n🫧🫧black_large_squaresquidblack_large_squareizakaya_lantern🫧")
        self.assertEqual((result.number, result.score_display, result.grid), (168, "175", "🫧🫧⬛🦑⬛🏮🫧"))

    def test_krillion_all_tiers(self):
        for grid in ("🫧🤡🐟🦑🏮🌟⬛", ":bubbles::clown::fish::squid::izakaya_lantern::star2::black_large_square:"):
            result = parse_game_message(f"Krillion #169 🦐\n300\n\n{grid}\n\nhttps://krillion.io")
            self.assertEqual(result.grid, "🫧🤡🐟🦑🏮🌟⬛")
            self.assertEqual(result.url, "https://krillion.io")

    async def test_rankings_and_personal_bests(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        DailyGameResults.__table__.create(engine)
        model = DailyGamesModel.__new__(DailyGamesModel)
        model.session = Session(engine)
        self.addCleanup(model.session.close)
        for user, number, points, guesses in [(1, 168, 415, 2), (1, 169, 385, 4), (2, 168, 390, 4)]:
            for share in [f"Krillion #{number} 🦐\n{points}", f"Wordle {number} {guesses}/6\n🟩"]:
                await model.add_result(1, 1, user, parse_game_message(share))

        for game, average, best in [("krillion", 400, 415), ("wordle", 3, 2)]:
            rows = await model.get_leaderboard(1, game, "")
            self.assertEqual([row.user_id for row in rows], [1, 2])
            self.assertEqual((rows[0].average, rows[0].best), (average, best))
        stats = await model.get_user_stats(1, 1)
        self.assertEqual([(row.game, row.best) for row in stats], [("Krillion", 415), ("Wordle", 2)])
