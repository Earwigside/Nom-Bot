import io
import os
import random
import asyncio
import fluxer
from fluxer import Embed, File
from fluxer.cog import Cog
from PIL import Image, ImageEnhance
from utils.Variables import TTT_CHANNEL_ID
from utils.Helper import send_temp_message

ASSET_FOLDER = os.path.join(os.path.dirname(__file__), "..", "assets")
TICTACTOE_FOLDER = os.path.join(ASSET_FOLDER, "tictactoe")

INACTIVITY_TIMEOUT = 300
OPPONENT_WAIT_TIME = 15
BOT_THINKING_TIME = 2

WIN_COMBINATIONS = [
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6)
]

CORNERS = (0, 2, 6, 8)

class TicTacToe(Cog):
    def __init__(self, bot):
        super().__init__(bot)
        self.bot = bot
        self.active_games = {}
        self.pending_requests = {}
        self.matchmaking_lock = asyncio.Lock()

    def is_in_games_channel(self, ctx):
        return ctx.channel.id == TTT_CHANNEL_ID

    def cancel_task(self, task):
        current_task = asyncio.current_task()
        if task and not task.done() and task != current_task:
            task.cancel()

    def close_game(self, game):
        if game.game_over:
            return False
        game.game_over = True
        self.active_games.pop(game.player1.id, None)
        self.active_games.pop(game.player2.id, None)
        self.cancel_task(game.inactivity_task)
        self.cancel_task(game.bot_task)
        return True

    async def end_game(self, game):
        async with game.lock:
            self.close_game(game)

    def restart_inactivity_timer(self, game):
        self.cancel_task(game.inactivity_task)
        game.inactivity_task = asyncio.create_task(self.inactivity_timeout(game))

    def pause_inactivity_timer(self, game):
        self.cancel_task(game.inactivity_task)
        game.inactivity_task = None

    async def inactivity_timeout(self, game):
        try:
            await asyncio.sleep(INACTIVITY_TIMEOUT)
            async with game.lock:
                if (game.game_over or asyncio.current_task() != game.inactivity_task):
                    return
                loser = game.turn
                winner = (game.player2 if loser == game.player1 else game.player1)
                if not self.close_game(game):
                    return
            await self.finish_game(game, message=(f"🚷 {loser.mention} didn't make a move in time. {winner.mention} wins due to inactivity!"), already_closed=True)
        except asyncio.CancelledError:
            pass

    async def finish_game(self, game, winner=None, message=None, already_closed=False):
        async with game.lock:
            if game.result_sent:
                return
            if not already_closed and not self.close_game(game):
                return
            game.result_sent = True
        if message:
            await send_temp_message(game.ctx, message, delete_after=False)
        elif winner:
            loser = (game.player2 if winner == game.player1 else game.player1)
            await send_temp_message(game.ctx, f"🟢 {winner.mention} wins! 🔴 {loser.mention} lost!", delete_after=False)
        else:
            await send_temp_message(game.ctx, f"🟠 The game is a draw between {game.player1.mention} and {game.player2.mention}!", delete_after=False)

    async def finish_game_message(self, game):
        await self.finish_game(game, already_closed=True)

    async def process_move(self, game, player, position, symbol):
        result = None
        bot_turn = False
        async with game.lock:
            if game.game_over:
                return
            expected_symbol = "o" if player == game.player1 else "x"
            if symbol != expected_symbol:
                await send_temp_message(game.ctx, f"⚠️ Wrong command! Use `{expected_symbol}` for your moves.", reply=True)
                return
            if not game.make_move(player, position, symbol):
                await send_temp_message(game.ctx, "⚠️ Invalid move! Choose an available position between 1 and 9.", reply=True)
                return
            if game.check_winner():
                self.close_game(game)
                result = player
            elif game.is_draw():
                self.close_game(game)
                result = "draw"
            else:
                game.switch_turn()
                if game.turn == self.bot.user:
                    self.pause_inactivity_timer(game)
                    bot_turn = True
                else:
                    self.restart_inactivity_timer(game)
            await game.update_board()
        # Start the bot outside the game lock
        if bot_turn and not game.game_over:
            game.bot_task = asyncio.create_task(self.bot_move(game))
        if result == "draw":
            await self.finish_game_message(game)
        elif result:
            await self.finish_game(game, winner=result, already_closed=True)

    async def make_move(self, ctx, position, symbol):
        if not self.is_in_games_channel(ctx):
            await send_temp_message(ctx, f"⚠️ You can only use Tic Tac Toe commands in <#{TTT_CHANNEL_ID}>.", reply=True)
            return
        game = self.active_games.get(ctx.author.id)
        if not game or game.game_over:
            await send_temp_message(ctx, "⚠️ You're not currently in a Tic Tac Toe game!", reply=True)
            return
        if game.turn != ctx.author:
            await send_temp_message(ctx, "⚠️ It's not your turn!", reply=True)
            return
        await self.process_move(game, ctx.author, position, symbol)

    async def bot_move(self, game):
        try:
            await asyncio.sleep(BOT_THINKING_TIME)
            async with game.lock:
                if game.game_over or game.turn != self.bot.user:
                    return
                bot_marker = ("❎" if game.player2 == self.bot.user else "⭕")
                player_marker = ("⭕" if bot_marker == "❎" else "❎")
                available = [i for i, value in enumerate(game.board) if value not in ("❎", "⭕")]
                if not available:
                    return
                # 1. Win if possible
                position = next((i for i in available if game.simulate_move(i, bot_marker)), None)
                # 2. Block the player's winning move
                if position is None:
                    position = next((i for i in available if game.simulate_move(i, player_marker)), None)
                # 3. Take the center
                if position is None and 4 in available:
                    position = 4
                # 4. Take a corner
                if position is None:
                    corners = [i for i in CORNERS if i in available]
                    if corners:
                        position = random.choice(corners)
                # 5. Take any available position
                if position is None:
                    position = random.choice(available)
                symbol = ("x" if game.player2 == self.bot.user else "o")
            await self.process_move(game, self.bot.user, position + 1, symbol)
        except asyncio.CancelledError:
            pass
        finally:
            if not game.game_over and game.turn == self.bot.user:
                self.restart_inactivity_timer(game)

    @Cog.command()
    async def ttt(self, ctx, action=None):
        if not self.is_in_games_channel(ctx):
            await send_temp_message(ctx, f"⚠️ You can only use Tic Tac Toe commands in <#{TTT_CHANNEL_ID}>.", reply=True)
            return
        player_id = ctx.author.id
        # Start a new pending game
        if action is None:
            async with self.matchmaking_lock:
                if player_id in self.active_games:
                    await send_temp_message(ctx, "⚠️ You're already in a game!", reply=True)
                    return
                if player_id in self.pending_requests:
                    await send_temp_message(ctx, "⚠️ You are already waiting for a game.", reply=True)
                    return
                token = object()
                self.pending_requests[player_id] = (ctx.author, token)
            embed = Embed(
                title="Tic Tac Toe - Join a Game",
                description=(f"📛 **{ctx.author.mention}** is looking for a Tic Tac Toe opponent!\n\n" 
                             f"React with **+ttt join** to join the game.\n\n" 
                             f"If nobody joins in `{OPPONENT_WAIT_TIME} seconds`, you'll play against **{self.bot.user.mention}**."),
                color=0x008000
            )
            embed.set_footer(text="Only one player can join. First come, first served!")
            await send_temp_message(ctx, embed=embed, reply=True ,delete_after=False)
            try:
                await asyncio.sleep(OPPONENT_WAIT_TIME)
            except asyncio.CancelledError:
                async with self.matchmaking_lock:
                    request = self.pending_requests.get(player_id)
                    if request and request[1] is token:
                        self.pending_requests.pop(player_id, None)
                raise

            async with self.matchmaking_lock:
                request = self.pending_requests.get(player_id)
                if not request or request[1] is not token:
                    return
                self.pending_requests.pop(player_id, None)
                if player_id in self.active_games:
                    return
                game = TicTacToeGame(self.bot, ctx.author, self.bot.user)
                self.active_games[player_id] = game
            
            await game.start(ctx)
            await send_temp_message(ctx, f"⚙️ No one joined in time. You're now playing against **{self.bot.user.display_name}** (the bot). You go first, {ctx.author.mention}!", delete_after=False)
            self.restart_inactivity_timer(game)
            return
        # Join an existing game
        if action.lower() == "join":
            async with self.matchmaking_lock:
                if player_id in self.active_games:
                    await send_temp_message(ctx, "⚠️ You're already in a game!", reply=True)
                    return
                available_requests = [(pid, player, token) for pid, (player, token) in self.pending_requests.items() if pid != player_id and pid not in self.active_games]
                if not available_requests:
                    await send_temp_message(ctx, "⚠️ No one else is waiting for a game. Start a new game with `+ttt`.", reply=True)
                    return
                player1_id, player1, token = random.choice(available_requests)
                self.pending_requests.pop(player1_id, None)
                # If the joining player had their own pending request,
                # cancel that request too.
                self.pending_requests.pop(player_id, None)
                game = TicTacToeGame(self.bot, player1, ctx.author)
                self.active_games[player1.id] = game
                self.active_games[player_id] = game

            await game.start(ctx)
            await send_temp_message(ctx, f"➡️ Game started between {player1.mention} and {ctx.author.mention}!\n" f"You go first, {player1.mention}.", delete_after=False)
            self.restart_inactivity_timer(game)
            return

        await send_temp_message(ctx, "⚠️ Invalid command. Use `+ttt` to start a game or `+ttt join` to join a game.", reply=True)

    @Cog.command()
    async def x(self, ctx, position: int):
        await self.make_move(ctx, position, "x")

    @Cog.command()
    async def o(self, ctx, position: int):
        await self.make_move(ctx, position, "o")

class TicTacToeGame:
    def __init__(self, bot, player1, player2):
        self.bot = bot
        self.player1 = player1
        self.player2 = player2
        self.turn = player1
        self.board = [str(i + 1) for i in range(9)]
        self.moves_made = 0
        self.game_over = False
        self.result_sent = False
        self.ctx = None
        self.lock = asyncio.Lock()
        self.inactivity_task = None
        self.bot_task = None

    async def start(self, ctx):
        self.ctx = ctx
        await self.update_board()

    def make_move(self, player, position, marker):
        if self.game_over or player != self.turn:
            return False
        try:
            position = int(position)
        except (TypeError, ValueError):
            return False
        if not 1 <= position <= 9:
            return False
        index = position - 1
        if self.board[index] in ("❎", "⭕"):
            return False
        self.board[index] = "❎" if marker == "x" else "⭕"
        self.moves_made += 1
        return True

    def simulate_move(self, index, marker):
        if self.board[index] in ("❎", "⭕"):
            return False
        test_board = self.board.copy()
        test_board[index] = marker
        return self.check_win_state(test_board, marker)

    @staticmethod
    def check_win_state(board, marker):
        return any(all(board[index] == marker for index in combination) for combination in WIN_COMBINATIONS) 

    def check_winner(self):
        return any(all(self.board[index] == self.board[combination[0]] for index in combination) 
                   and self.board[combination[0]] in ("❎", "⭕") for combination in WIN_COMBINATIONS)

    def is_draw(self):
        return self.moves_made == 9 and not self.check_winner()

    def switch_turn(self):
        self.turn = (self.player2 if self.turn == self.player1 else self.player1)

    async def update_board(self):
        tile_size = 90
        board_image = Image.new("RGBA", (tile_size * 3, tile_size * 3), "#FFFFFF")

        for i, value in enumerate(self.board):
            if value == "❎":
                img_path = os.path.join(TICTACTOE_FOLDER, "x.png")
            elif value == "⭕":
                img_path = os.path.join(TICTACTOE_FOLDER, "o.png")
            else:
                img_path = os.path.join(TICTACTOE_FOLDER, f"{value}.png")
            with Image.open(img_path) as source:
                tile = source.resize((tile_size, tile_size))
                tile = ImageEnhance.Sharpness(tile).enhance(3.0)
                x = (i % 3) * tile_size
                y = (i // 3) * tile_size
                board_image.paste(tile, (x, y))
        buffer = io.BytesIO()
        board_image.save(buffer, format="PNG")
        buffer.seek(0)
        file = File(buffer, filename="board.png")
        embed = Embed(
            title=(f"Tic Tac Toe - {self.player1.mention} vs {self.player2.mention}"),
            description=f"**{self.turn.display_name}'s Turn**",
            color=0x008000
        )
        embed.set_image(url="attachment://board.png")
        embed.add_field(
            name="Game Instructions:",
            value=(f"**{self.player1.display_name}**: Use `+o <number>` to place ⭕.\n"
                   f"**{self.player2.display_name}**: Use `+x <number>` to place ❎."),
            inline=False
        )
        embed.set_footer(text=f"Action performed by {self.bot.user.display_name}", icon_url=self.bot.user.avatar_url)
        await send_temp_message(self.ctx, content=f"**{self.turn.mention}**", file=file, embed=embed, delete_after=False)

async def setup(bot):
    await bot.add_cog(TicTacToe(bot))
