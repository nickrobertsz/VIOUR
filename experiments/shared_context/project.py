"""The small project that every agent shares: a specification, two source files, four tasks with tests. Facts needed by the tests stand only in the specification."""
TYPES = '''#pragma once
// types.h - shared by all modules of the quay library
#include <cstdint>
#include <vector>
namespace quay {
struct Box { int id; double mass_kg; int bay; int row; bool cooled; };
struct Move { int box; int from_bay; int to_bay; };
}
'''
LIMITS = '''#pragma once
// limits.h - helpers of the quay library, already finished
#include "types.h"
namespace quay {
inline bool same_bay(const Box& a, const Box& b) { return a.bay == b.bay; }
inline double tonnes(const Box& b) { return b.mass_kg / 1000.0; }
}
'''
SECTIONS = [
 "1. Purpose\nThe quay library plans how cranes move boxes on a quay. It is header-only C++20 in namespace quay. Every module includes \"types.h\" and, when it needs them, the helpers of \"limits.h\". Modules do not include each other unless their task says so. No exceptions, no global state, all free functions are inline.",
 "2. Cranes\nThe trolley of a crane moves at 2.4 metres per second. A bay is 6.5 metres wide. Picking up a box takes 11 seconds and setting it down takes 14 seconds. A crane never lifts more than 32500 kg; a box heavier than that is refused.",
 "3. Cooled boxes\nA cooled box may be without power for at most 25 minutes. The power check is run every 90 seconds. A cooled box must stand in a row with an even number.",
 "4. Tariff\nMoving a box costs 18 credits. Every full tonne above 20 tonnes adds 3 credits. A cooled box adds 7 credits to the price. Moves inside the same bay cost half of the whole sum.",
 "5. Balance\nThe quay is balanced when the total mass on the bays below 12 and the total mass on the bays from 12 on differ by no more than 40000 kg.",
 "6. Order of work\nThe order of moves is by mass, heaviest first. Boxes of the same mass are ordered by id, smallest first. Boxes that a crane refuses are left out of the order."]
TASKS = {
 'time': ("Write move_time.h with `inline double move_seconds(const Box& b, int to_bay)`: the seconds that a crane needs to pick up the box, move the trolley from the box's bay to to_bay, and set the box down. Return -1.0 when the crane refuses the box.", 'move_time.h', ['2.4', '6.5', '11', '14', '32500']),
 'price': ("Write price.h with `inline double move_price(const Box& b, int to_bay)`: the price in credits of moving the box to to_bay, by the tariff of the specification.", 'price.h', ['18', '3', '7', '20']),
 'order': ("Write order.h with `inline std::vector<int> work_order(const std::vector<Box>& boxes)`: the ids of the boxes in the order of work of the specification.", 'order.h', ['32500']),
 'check': ("Write check.h with `inline bool balanced(const std::vector<Box>& boxes)` (is the quay balanced?), `inline bool well_placed(const Box& b)` (is the row allowed for this box?) and `inline int power_checks()` (how many whole power checks fit into the longest time that a cooled box may be without power).", 'check.h', ['12', '40000', '25', '90'])}
TESTS = {
 'time': '''#include "move_time.h"\n#include <cmath>\n#include <cstdio>\nusing namespace quay;\nint main(){ Box b{1,20000,3,1,false}; double t=move_seconds(b,7); if(std::fabs(t-(25+4*6.5/2.4))>1e-6){std::printf("20 t box from bay 3 to 7: got %f expected %f\\n",t,25+4*6.5/2.4);return 1;} t=move_seconds(b,1); if(std::fabs(t-(25+2*6.5/2.4))>1e-6){std::printf("from bay 3 to 1: got %f expected %f\\n",t,25+2*6.5/2.4);return 1;} b.mass_kg=32500; if(move_seconds(b,3)!=25){std::puts("32500 kg is allowed, same bay must take 25 s");return 1;} b.mass_kg=32501; if(move_seconds(b,3)!=-1.0){std::puts("32501 kg must be refused with -1");return 1;} }''',
 'price': '''#include "price.h"\n#include <cmath>\n#include <cstdio>\nusing namespace quay;\nstatic int bad(const char*w,double g,double e){ if(std::fabs(g-e)<1e-9)return 0; std::printf("%s: got %f expected %f\\n",w,g,e); return 1; }\nint main(){ Box b{1,19000,3,1,false}; int r=bad("19 t, other bay",move_price(b,4),18); b.mass_kg=23900; r|=bad("23.9 t, other bay",move_price(b,4),27); b.cooled=true; r|=bad("23.9 t cooled, other bay",move_price(b,4),34); r|=bad("23.9 t cooled, same bay",move_price(b,3),17); return r; }''',
 'order': '''#include "order.h"\n#include <cstdio>\nusing namespace quay;\nint main(){ std::vector<Box> v{{5,1000,0,0,false},{2,30000,1,0,false},{9,32600,1,0,false},{1,1000,2,0,true},{7,32500,2,0,false}}; auto o=work_order(v); std::vector<int> e{7,2,1,5}; if(o!=e){ std::printf("expected 7 2 1 5, got"); for(int i:o)std::printf(" %d",i); std::puts(""); return 1;} if(!work_order({}).empty())return 1; }''',
 'check': '''#include "check.h"\n#include <cstdio>\nusing namespace quay;\nint main(){ std::vector<Box> v{{1,30000,11,0,false},{2,30000,0,0,false},{3,20000,12,0,false}}; if(!balanced(v)){std::puts("60000 against 20000 kg must be balanced");return 1;} v[2].mass_kg=19999; if(balanced(v)){std::puts("60000 against 19999 kg must not be balanced");return 1;} if(!well_placed({1,1,1,3,false})||well_placed({1,1,1,3,true})||!well_placed({1,1,1,4,true})){std::puts("well_placed is wrong");return 1;} if(power_checks()!=16){std::printf("power_checks: got %d expected 16\\n",power_checks());return 1;} }'''}
def filler(n):
    """More sections, about other machines of the harbour, with similar numbers that must not be mixed up."""
    names = ['reach stacker', 'terminal tractor', 'mobile harbour crane', 'rail loader', 'barge conveyor', 'empty handler', 'straddle carrier', 'pilot boat', 'weighbridge', 'gate lane', 'fuel lorry', 'inspection drone']
    return [f"{7+i}. Annex: {names[i%len(names)]} type {chr(65+i%26)}{i}\nThe {names[i%len(names)]} is not a crane and is not planned by this library. It moves at {1.1+0.3*i:.1f} metres per second, takes {20+3*i} seconds to couple and {17+2*i} seconds to release, and carries up to {9000+1700*i} kg. Its hire costs {40+5*i} credits, plus {2+i%5} credits for every hour after {4+i%6} hours. It is serviced every {30+4*i} days in hall {1+i%7}, and its battery is checked every {60+15*i} seconds." for i in range(n)]
def spec(sections):
    s = SECTIONS[:3]+filler(sections)[:sections//2]+SECTIONS[3:]+filler(sections)[sections//2:]
    return "# The quay library: specification\n\n"+'\n\n'.join(s)+f"\n\n# Source files\n\ntypes.h:\n```cpp\n{TYPES}```\n\nlimits.h:\n```cpp\n{LIMITS}```"
