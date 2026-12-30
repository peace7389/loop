// The in-site flows of multi-flow, drawn "leaf to leaf" (the operator's answer, 2026-12-30 23:08): the generator's own random source
// (longcable.cc GenerateTraffic: std::mt19937_64 seeded with the trafficSeed, std::shuffle, then the start times from the same source with
// std::uniform_real_distribution(0, startSpreadUs), written as the generator writes a line), but a draw that always succeeds: leaf by
// leaf in order, the servers of the other leaf of its site are shuffled and the leaf's servers, in order, send to them one each.
// Written for the reference network only (servers 0..L*H-1, server h under leaf h / H, every site two leaves); the branch program's
// multi_flow does the same on the program's own records of servers, leaves and sites, and check_multi_flow.py compares the two.
//   insite SEED LEAVES HOSTS_PER_LEAF LEAF_SITES FLOW_SIZE_MB START_SPREAD_US      (the list on standard output)
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

int
main(int argc, char** argv)
{
    if (argc != 7)
    {
        std::cerr << "insite SEED LEAVES HOSTS_PER_LEAF LEAF_SITES FLOW_SIZE_MB START_SPREAD_US\n";
        return 2;
    }
    uint32_t seed = (uint32_t)std::stoul(argv[1]);
    int L = std::stoi(argv[2]), H = std::stoi(argv[3]);
    std::string sites = argv[4];
    double flowSizeMb = std::stod(argv[5]), spread = std::stod(argv[6]);
    if ((int)sites.size() != L)
    {
        std::cerr << "LEAF_SITES must have one letter a leaf\n";
        return 2;
    }
    std::mt19937_64 rng(seed);
    std::vector<std::pair<uint32_t, uint32_t>> pairs;
    for (int l = 0; l < L; l++)
    {
        int other = -1, n = 0;
        for (int m = 0; m < L; m++)
            if (m != l && sites[m] == sites[l])
            {
                other = m;
                n++;
            }
        if (n != 1)
        {
            std::cerr << "every site must hold exactly two leaves\n";
            return 2;
        }
        std::vector<uint32_t> d;
        for (int j = 0; j < H; j++)
            d.push_back((uint32_t)(other * H + j));
        std::shuffle(d.begin(), d.end(), rng);
        for (int j = 0; j < H; j++)
            pairs.push_back({(uint32_t)(l * H + j), d[j]});
    }
    uint64_t size = (uint64_t)llround(flowSizeMb * 1e6);
    std::uniform_real_distribution<double> start(0, spread);
    std::ostringstream o;
    o << "# in-site flows of multi_flow (leaf to leaf), seed " << seed << "\n" << pairs.size() << "\n# src dst size_bytes start_us\n";
    for (auto& pr : pairs)
        o << pr.first << " " << pr.second << " " << size << " " << (spread > 0 ? start(rng) : 0.0) << "\n";
    std::cout << o.str();
    return 0;
}
