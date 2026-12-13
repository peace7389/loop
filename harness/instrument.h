// An instrument: C++ that only listens to one simulation and writes one record. Write file-scope variables (numbers, std::vector,
// std::map, std::unordered_map, std::set, std::deque, std::array, std::pair; std::min, std::max, std::sort, sqrt, fabs) and the
// events you need, with exactly the parameters below; leave the others out. Nothing else is there: no #include, no files, no
// output but row(), no names from ns-3. t: seconds of simulated time. bytes: as on the cable.
struct Port { int id, kind, leaf, spine, server; };
//   id: the ports record's row (its column port); kind: 0 a leaf's port to a server, 1 up_short, 2 up_long, 3 down_short,
//   4 down_long, -1 a server's own port; leaf, spine, server: the leaf, spine (0, 1, ...) and server it is at or leads to, -1 if none
struct Pkt { int flow, bytes; bool data, ack, nack, notice; };   // flow: the flows record's row, -1 if none; notice: a congestion notice
struct Flow { int id, src, dst; bool cross; double bytes; };      // src, dst: servers; cross: between the sites; bytes: its size
int ports();  int flows();                     // how many
const Port& port(int id);  const Flow& flow(int id);
double queued(const Port& p);                  // data bytes waiting in p's queue now (a switch's port; 0 for a server's)
bool paused(const Port& p);                    // p may not send now: the other end paused it
double delivered(int flow);                    // bytes its receiver has in order now
double sent(int flow);                         // data bytes its server has put on the cable so far, resends included
void columns(const char* names);               // once, in start: "t,a,b" (one row per time, in time order) or "port,a" / "flow,a" (one row for each)
void row(std::initializer_list<double> v);     // one row, as many values as columns; at most 100,000 rows
// the events (write those you need):
void start();                                                   // once, before the first packet
void tick(double t);                                            // every `every` seconds (the request's every)
void enqueue(double t, const Port& p, const Pkt& k);            // a data packet entered the queue of a switch's port p
void dequeue(double t, const Port& p, const Pkt& k);            // it left that queue, onto p's cable
void mark(double t, const Port& p);                             // a data packet leaving p was marked (ECN)
void drop(double t, const Port& in, const Pkt& k);              // a switch had no room for a packet that came in at port in
void pause(double t, const Port& p, bool on);                   // p was paused (on) or let go by the other end
void send(double t, const Flow& f, const Pkt& k, bool resend);  // f's server put a data packet on its cable; resend: sent before
void forward(double t, const Port& in, const Port& out, const Pkt& k);  // a switch passed any packet from port in to port out
void done(double t, const Flow& f);                             // f's receiver has all of its data
void end(double t);                                             // once, at the end of the run
