// What makes instrument.h work, which the researcher does not see (2026-12-13, plans/2026-12-13-instruments-design.md): the standard
// headers it may use, the types and functions it is given, and the events' declarations. instruments.source() puts the researcher's text
// after it, inside namespace instr, and then one extern "C" entry per event the text has. The layout of Port, Pkt, Flow and Api must be
// the simulator's own (scratch/longcable/longcable.cc, namespace instr_abi).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <deque>
#include <initializer_list>
#include <limits>
#include <map>
#include <numeric>
#include <set>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace instr
{
struct Port
{
    int id, kind, leaf, spine, server;
};
struct Pkt
{
    int flow, bytes;
    bool data, ack, nack, notice;
};
struct Flow
{
    int id, src, dst;
    bool cross;
    double bytes;
};
struct Api
{
    int (*ports)();
    int (*flows)();
    const Port* (*port)(int);
    const Flow* (*flow)(int);
    double (*queued)(int);
    int (*paused)(int);
    double (*delivered)(int);
    double (*sent)(int);
    void (*columns)(const char*);
    void (*row)(const double*, int);
    void (*fail)(const char*);
};
inline const Api* api_ = nullptr;
inline int ports() { return api_->ports(); }
inline int flows() { return api_->flows(); }
inline const Port& port(int id) { return *api_->port(id); }
inline const Flow& flow(int id) { return *api_->flow(id); }
inline double queued(const Port& p) { return api_->queued(p.id); }
inline bool paused(const Port& p) { return api_->paused(p.id) != 0; }
inline double delivered(int flow) { return api_->delivered(flow); }
inline double sent(int flow) { return api_->sent(flow); }
inline void columns(const char* names) { api_->columns(names); }
inline void row(std::initializer_list<double> v) { api_->row(v.begin(), (int)v.size()); }
void start();
void tick(double t);
void enqueue(double t, const Port& p, const Pkt& k);
void dequeue(double t, const Port& p, const Pkt& k);
void mark(double t, const Port& p);
void drop(double t, const Port& in, const Pkt& k);
void pause(double t, const Port& p, bool on);
void send(double t, const Flow& f, const Pkt& k, bool resend);
void forward(double t, const Port& in, const Port& out, const Pkt& k);
void done(double t, const Flow& f);
void end(double t);
} // namespace instr
