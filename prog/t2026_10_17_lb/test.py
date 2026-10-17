import collections
import io

FN    = '23-01.txt' # was 474.99
DIR   = False
START = 1
END   = 100

edges = collections.defaultdict( dict )
dests = set()
with io.open( FN, mode = 'r', encoding = 'utf-8' ) as f:
    for line in f:
        #print( f'|{line}|' )
        nums_s              = line.split()
        #print( f'{nums_s}' )
        src                 = int  ( nums_s[ 0 ] )
        dst                 = int  ( nums_s[ 1 ] )
        weight              = float( nums_s[ 2 ] )
        dests              |= { dst, }
        edges[ dst ][ src ] = weight
        if not DIR:
            dests              |= { src, }
            edges[ src ][ dst ] = weight

dst_list = sorted( dests )
paths    = {
    START : 0,
}
while True:
    has_updates = False
    for dst in dst_list:
        for src, weight in ( edges.get( dst ) or {} ).items():
            if ( p_src := paths.get( src ) ) is None: continue
            w_src = p_src + weight
            if ( p_dst := paths.get( dst ) ) is None or p_dst > w_src:
                paths[ dst ] = w_src
                has_updates  = True
    if not has_updates: break
need = paths.get( END )
if need is None:
    print( f'Found no path from {START} to {END}' )
else:
    print( f'Found peth of {need} length from {START} to {END}' )
