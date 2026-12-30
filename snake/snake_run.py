"""

Run from the current folder
python snake_run

snake/data/446133__justinvoke__crack-shatter.wav
from https://freesound.org/people/JustInvoke/sounds/446133/
Attribution 4.0

snake/data/770339__mastersoundboy2005__pig-squealing-sound-effect.wav
from https://freesound.org/people/Mastersoundboy2005/sounds/770339/
Creative Commons

snake/data/254892__tsidilin__bubble-pop-out.wav
from https://freesound.org/people/tsidilin/sounds/254892/
Creative Commons

"""



from   __future__  import annotations
import curses
import dataclasses
import os
import random
import time
import typing

import pygame as pg


DIR_DATA         = 'data'
SND_FOOD         = '446133__justinvoke__crack-shatter.wav'
SND_FOOD_EXPIRED = '254892__tsidilin__bubble-pop-out.wav'
SND_SELF         = '770339__mastersoundboy2005__pig-squealing-sound-effect.wav'


@dataclasses.dataclass( frozen = True )
class ColorRgb:
    MAX_V = 1000

    r : int
    g : int
    b : int

    @classmethod
    def val_from_std256( cls, val : int ) -> int: return int( val * cls.MAX_V / 255 )
    @classmethod
    def val_from_hex   ( cls, val : str ) -> int: return cls.val_from_std256( int( val, 16 ) )
    @classmethod
    def from_hex( cls, color_hex : str ) -> typing.Self:
        return cls(
            r = cls.val_from_hex( color_hex[   : 2 ] ),
            g = cls.val_from_hex( color_hex[ 2 : 4 ] ),
            b = cls.val_from_hex( color_hex[ 4 : 6 ] ),
        )


class Colors:
    black            = 32
    white            = 33
    wd0              = 34
    red              = 35
    green            = 36
    blue             = 37
    yellow           = 38

    pair_default     = ( white, black )
    pair_snake       = 16
    pair_snake2      = 17
    pair_food_early  = 18
    pair_food_mature = 19
    pair_food_dry    = 20

    colors = (
        ( black , ColorRgb.from_hex( '000000' ) ),
        ( white , ColorRgb.from_hex( 'ffffff' ) ),
        ( wd0   , ColorRgb.from_hex( 'd0d0d0' ) ),
        ( red   , ColorRgb.from_hex( 'ff0000' ) ),
        ( green , ColorRgb.from_hex( '00ff00' ) ),
        ( blue  , ColorRgb.from_hex( '0000ff' ) ),
        ( yellow, ColorRgb.from_hex( 'ffff00' ) ),
    )
    pairs  = (
        ( pair_snake      , white , black ),
        ( pair_snake2     , wd0   , black ),
        ( pair_food_early , green , black ),
        ( pair_food_mature, yellow, black ),
        ( pair_food_dry   , red   , black ),
    )

    @classmethod
    def attr( cls, pair : int, bold = False ): 
        return curses.color_pair( pair ) | ( curses.A_BOLD if bold else 0 )

    @classmethod
    def init( cls ):
        curses.start_color()
        for idx, color in cls.colors:
            curses.init_color( idx, color.r, color.g, color.b )
        curses.assume_default_colors( cls.pair_default[ 0 ], cls.pair_default[ 1 ] )
        for idx, fg, bg in cls.pairs:
            curses.init_pair( idx, fg, bg )


@dataclasses.dataclass()
class SoundEffect:
    snd: pg.mixer.Sound  |None
    chn: pg.mixer.Channel|None = None

    def play( self, wait = False ):
        if not self.snd: return
        if     self.chn and not self.chn.get_busy(): self.chn = None
        if not self.chn                            : self.chn = self.snd.play()
        while wait and self.chn and self.chn.get_busy():
            pg.time.wait( 1000 )


@dataclasses.dataclass()
class Options:
    time_step_ms     : int                 = 20
    time_sleep       : float               = time_step_ms / 1000
    rows             : int                 = 25
    cols             : int                 = 80
    speed_base       : float               = 2
    line_accel       : float               = 10
    ch_food                                = 'X'
    ch_snake                               = 'O' # '\u26aa'
    ch_snake_head                          = 'O' # '\u2b24'
    ch_snake_tail                          = 'o' # '\u26ac'
    ch_space                               = ' '
    snd_crack        : pg.mixer.Sound|None = None
    snd_self         : pg.mixer.Sound|None = None
    snd_food_expired : pg.mixer.Sound|None = None

    def calc_cell_idx( self, row, col ): return    row * self.cols +    col
    def calc_pt_idx  ( self, pt       ): return pt.row * self.cols + pt.col
    def pt_from_idx  ( self, idx      ): return Point( row = int( idx / self.cols ), col = idx % self.cols )


@dataclasses.dataclass
class Point:
    row : int = 0
    col : int = 0


@dataclasses.dataclass
class Food:
    KIND_SIMPLE         = 'simple'
    FOOD_MAX            = 20
    SIMPLE_LIFE         = 25
    SIMPLE_MATURE       = 14
    SIMPLE_DRY          = 21
    SIMPLE_BORN         =  5
    SIMPLE_OFS          =  2
    SIMPLE_STAGE_EARLY  = 1
    SIMPLE_STAGE_MATURE = 2
    SIMPLE_STAGE_DRY    = 3

    pt         : Point
    kind       : str
    born       : int
    stage      : int
    mature     : int
    dry        : int
    expiration : int


class State:
    def __init__( self, opts :  Options, wnd ):
        self.exit       = False
        self.changed    = False
        self.key        = None
        self.time       = 0
        self.wnd        = wnd
        self.opts       = opts
        self.effect_crack         = SoundEffect( snd = opts.snd_crack        )
        self.effect_self          = SoundEffect( snd = opts.snd_self         )
        self.effect_food_expired  = SoundEffect( snd = opts.snd_food_expired )
        self.tail          : list[ Point ] = [ Point( row = int( opts.rows / 2 ), col = int( opts.cols / 2 ) ) ]
        self.dir           :       Point   = Point( row = 0, col = 1 )
        self.accel_line = 0
        self.acc        = 0
        self.food          : list[ Food  ] = []
        self.all        = { self.opts.calc_cell_idx( r, c ) for r in range( self.opts.rows ) for c in range( self.opts.cols ) }
        # draw snake
        self.draw_tail( self.tail )

    def get_free_cels( self ) -> set:
        return ( self.all
                - { self.opts.calc_pt_idx(   pt ) for pt in self.tail }
                - { self.opts.calc_pt_idx( f.pt ) for f  in self.food }
                )

    def draw_pt( self, pt : Point, ch, attr = None ):
        #self.wnd.addch( pt.row, pt.col, ch )
        if attr is not None:
            self.wnd.addch( pt.row, pt.col, ord( ch ), attr )
        else:
            self.wnd.addch( pt.row, pt.col, ord( ch ) )

    def erase_pt( self, pt : Point ):
        self.draw_pt( pt, self.opts.ch_space )

    def draw_tail( self, tail ):
        cnt = len( tail )
        for idx, pt in enumerate( tail ):
            if   idx == cnt - 1            : ch = self.opts.ch_snake_head; attr = Colors.attr( Colors.pair_snake, bold = True )
            elif idx == 0                  : ch = self.opts.ch_snake_tail; attr = Colors.attr( Colors.pair_snake  )
            elif ( cnt - 1 - idx ) % 2 == 1: ch = self.opts.ch_snake     ; attr = Colors.attr( Colors.pair_snake2 )
            else                           : ch = self.opts.ch_snake     ; attr = Colors.attr( Colors.pair_snake  )
            self.draw_pt( pt, ch, attr )

    def do( self ):
        self.do_food ()
        self.do_snake()
        if self.exit: return

        if self.key: self.exit = True

    def do_food( self ):
        # remove expired
        for f in self.food:
            if f.expiration <= self.time: 
                self.erase_pt( f.pt )
                self.changed = True
                # sound
                self.effect_food_expired.play()
                continue
            if f.stage < Food.SIMPLE_STAGE_DRY    and f.dry    <= self.time:
                f.stage = Food.SIMPLE_STAGE_DRY
                self.draw_pt( f.pt, self.opts.ch_food, Colors.attr( Colors.pair_food_dry    ) )
                self.changed = True
                continue
            if f.stage < Food.SIMPLE_STAGE_MATURE and f.mature <= self.time:
                f.stage = Food.SIMPLE_STAGE_MATURE
                self.draw_pt( f.pt, self.opts.ch_food, Colors.attr( Colors.pair_food_mature ) )
                self.changed = True
                continue
        self.food = [ f for f in self.food if f.expiration > self.time ]
        # simple
        if len( self.food ) < Food.FOOD_MAX and self.time % int( Food.SIMPLE_BORN / self.opts.time_sleep ) == int( Food.SIMPLE_OFS / self.opts.time_sleep ):
            free_cels = self.get_free_cels()
            if free_cels:
                food_pt = self.opts.pt_from_idx( random.choice( list( free_cels ) ) )
                self.food.append( Food(
                    pt         = food_pt,
                    kind       = Food.KIND_SIMPLE,
                    born       = self.time,
                    stage      = Food.SIMPLE_STAGE_EARLY,
                    mature     = self.time + Food.SIMPLE_MATURE / self.opts.time_sleep,
                    dry        = self.time + Food.SIMPLE_DRY    / self.opts.time_sleep,
                    expiration = self.time + Food.SIMPLE_LIFE   / self.opts.time_sleep,
                ) )
                self.draw_pt( food_pt, self.opts.ch_food, Colors.attr( Colors.pair_food_early ) )
                self.changed = True

    def do_snake( self ):
        # snake direction
        if   self.key == 'KEY_LEFT' : new_dir = Point( row =  0, col = -1 ); self.key = None
        elif self.key == 'KEY_RIGHT': new_dir = Point( row =  0, col =  1 ); self.key = None
        elif self.key == 'KEY_UP'   : new_dir = Point( row = -1, col =  0 ); self.key = None
        elif self.key == 'KEY_DOWN' : new_dir = Point( row =  1, col =  0 ); self.key = None
        else                        : new_dir = None
        if new_dir:
            self_collision = new_dir.row * self.dir.row + new_dir.col * self.dir.col
            if self_collision < 0:
                # sound
                self.effect_self.play( wait = True )
                self.exit = True
                return
            if new_dir != self.dir: self.dir = new_dir
        # snake mode
        self.acc += min( 1, self.opts.speed_base * ( 1 + self.accel_line ) * self.opts.time_sleep )
        if self.acc >= 1:
            # new point
            prev_pt    = self.tail[ -1 ]
            new_pt     = Point( row = prev_pt.row, col = prev_pt.col )
            new_pt.row = ( new_pt.row + self.opts.rows + self.dir.row ) % self.opts.rows
            new_pt.col = ( new_pt.col + self.opts.cols + self.dir.col ) % self.opts.cols
            # self-collision
            if any(( new_pt == pt for pt in self.tail )):
                # sound
                self.effect_self.play( wait = True )
                self.exit = True
                return
            # food collision
            for f_idx, f in enumerate( self.food ):
                if f.pt == new_pt: break
            else: f = None; f_idx = -1
            if f:
                self.food = self.food[ : f_idx ] + self.food[ f_idx + 1 : ]
                # speed up
                self.accel_line += self.opts.line_accel / 100
                # sound
                self.effect_crack.play()
            # step forward
            self.acc  -= 1
            # draw
            if not f: self.erase_pt( self.tail[ 0 ] )
            self.changed = True
            # adjust tail
            if f: self.tail += [ new_pt ]
            else: self.tail  = self.tail[ 1: ] + [ new_pt ]
            self.draw_tail( self.tail )



if __name__ == '__main__':
    # import locale
    # locale.setlocale( locale.LC_ALL,'' )    
    pg.mixer.init()
    opts                   = Options()
    opts.snd_crack         = pg.mixer.Sound( os.path.join( DIR_DATA, SND_FOOD         ) )
    opts.snd_self          = pg.mixer.Sound( os.path.join( DIR_DATA, SND_SELF         ) )
    opts.snd_food_expired  = pg.mixer.Sound( os.path.join( DIR_DATA, SND_FOOD_EXPIRED ) )
    state          = None
    scr            = curses.initscr()
    try:
        Colors.init()
        # colors = curses.COLORS
        # pairs  = curses.COLOR_PAIRS
        curses.curs_set(0)
        wnd = scr.subwin( opts.rows, opts.cols, 0, 0 )
        wnd.leaveok( True )
        wnd.nodelay( True )
        wnd.keypad ( True )
        wnd.border()
        wnd.refresh()
        state = State( opts = opts, wnd = wnd )
        while True:
            state.changed = False
            # key
            try:
                state.key = wnd.getkey()
            except Exception:
                state.key = None
            state.do()
            if state.changed: wnd.refresh()
            if state.exit   : break
            state.time += 1
            time.sleep( opts.time_sleep )
    finally:
        curses.endwin()
        pg.quit()
    print( f'\n\n{'-' * 16}\n.bye.\n{'-' * 16}' )
    if state:
        print( f'Time: {state.time * opts.time_sleep:.1f} s' )
        print( f'Tail: {len( state.tail )}' )
        if state.key:
            print( f'Key : {state.key}' )
        # print( f'Colors: {colors}')
        # print( f'Colors pairs: {pairs}')




