#pragma once
#include <memory>
// Shared immutable recurrent checkpoints survive a slot switch. Target history
// and device copies are process-local. A stale ticket is a normal cache miss.
constexpr int save_bank = -2, restore_bank = -3;
using Partial = std::map<int, std::shared_ptr<prefix::Snapshot>>;
struct Bank {
    struct Entry {
        prefix::Snapshot full;
        Partial partial;
        int position = 0;
        std::vector<int32_t> history;
    };
    std::map<int, Entry> entries;
    bool save(int id, llama_context *ctx, int pos, const Partial &p) {
        if (id<=0 || pos<512 || pos>27000) return false;
        while (entries.size()>=2) entries.erase(entries.begin());
        auto &e=entries[id];
        e.position=pos;
        e.partial=p;
        try {
            if (e.full.save(ctx,LLAMA_STATE_SEQ_FLAGS_NONE)) return true;
        } catch (const std::exception &err) {
            fprintf(stderr,"bank save failed: %s\n",err.what());
        }
        entries.erase(id);
        return false;
    }
    bool load(int id,llama_context *ctx, int &pos, Partial &p) {
        auto it=entries.find(id);
        if (it==entries.end()) return false;
        auto &e=it->second;
        try {
            if (!e.full.restore(ctx,LLAMA_STATE_SEQ_FLAGS_NONE)) return false;
            p=e.partial;
            pos=e.position;
            return true;
        } catch (const std::exception &err) {
            fprintf(stderr,"bank restore failed: %s\n",err.what());
            return false;
        }
    }
};
