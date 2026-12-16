"""Apply to a *copy* of the 20261214 three-stage release, then rebuild bridge and peer."""
from pathlib import Path
import shutil
import sys

rel = Path(sys.argv[1])
src = rel/'src'
for name in ['hooks.inc','bank.hpp']:
    shutil.copyfile(Path(__file__).with_name(name),src/name)

def edit(path,*changes):
    text=path.read_text()
    for old,new in changes:
        assert text.count(old)==1,(path.name,old)
        text=text.replace(old,new)
    path.write_text(text)

edit(src/'device-state.hpp',
     ('sscanf(tensor->name, "cache_s_l%d", &layer) != 1)', '''sscanf(tensor->name, "cache_s_l%d", &layer) != 1 &&
            sscanf(tensor->view_src ? tensor->view_src->name : tensor->name,"cache_k_l%d",&layer)!=1 &&
            sscanf(tensor->view_src ? tensor->view_src->name : tensor->name,"cache_v_l%d",&layer)!=1)'''),
     ('bool save(llama_context *ctx)', 'bool save(llama_context *ctx, llama_state_seq_flags mode=LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY)'),
     ('bool restore(llama_context *ctx) const','bool restore(llama_context *ctx, llama_state_seq_flags mode=LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY) const'),
     ('state_write(layout, 0, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);', 'state_write(layout,0,mode);'),
     ('state_read(reader,0,LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);','state_read(reader,0,mode);'),
     ('layout.bytes + (384u<<20)','layout.bytes + (mode==LLAMA_STATE_SEQ_FLAGS_NONE ? (900u<<20) : (384u<<20))'))
edit(src/'peer.cpp',
     ('#include "checkpoint.hpp"', '#include "checkpoint.hpp"\n#include "bank.hpp"'),
     ('std::map<int, prefix::Snapshot> snapshots;', 'Partial snapshots; Bank bank;'),
     ('if (command == save_prefix) {','''if(command==save_bank) return bank.save(prefix,ctx,start,snapshots);
        if(command==restore_bank) {
            bool ok=bank.load(prefix,ctx,start,snapshots);
            bank.entries.erase(prefix);
            return ok;
        }
        if (command == save_prefix) {'''),
     ('if (!snapshots[prefix].save(ctx)) {','''snapshots[prefix]=std::make_shared<prefix::Snapshot>();
            if (!snapshots[prefix]->save(ctx)) {'''),
     ('saved->second.restore(ctx)','saved->second->restore(ctx)'),
     ('n == save_prefix || n == restore_prefix','n == save_prefix || n == restore_prefix || n==save_bank || n==restore_bank'))
edit(src/'bridge.cpp',
     ('#include "checkpoint.hpp"', '#include "checkpoint.hpp"\n#include "bank.hpp"'),
     ('std::map<int,prefix::Snapshot> target_cache;', ''),
     ('size_t llama_state_seq_get_size_ext(', '#include "hooks.inc"\nsize_t llama_state_seq_get_size_ext('),
     ('return original(ctx, seq, checkpoint_flags(ctx, flags));','''if(is_target(ctx,seq,flags)) return sizeof(Ticket);
    return original(ctx, seq, checkpoint_flags(ctx, flags));'''),
     ('return original(ctx, dst, size, seq, checkpoint_flags(ctx, flags));','''if(is_target(ctx,seq,flags) && size==sizeof(Ticket)) return archive_prompt(ctx,dst);
    return original(ctx, dst, size, seq, checkpoint_flags(ctx, flags));'''),
     ('return original(ctx, src, size, seq, checkpoint_flags(ctx, flags));','''if(is_target(ctx,seq,flags) && size==sizeof(Ticket)){
        Ticket ticket{};
        memcpy(&ticket,src,sizeof(ticket));
        if(ticket.signature==signature) return resume_prompt(ctx,ticket);
        return 0;
    }
    return original(ctx, src, size, seq, checkpoint_flags(ctx, flags));'''),
     ('auto &snapshot = target_cache[pos];','''target_cache[pos]=std::make_shared<prefix::Snapshot>();
    auto &snapshot = *target_cache[pos];'''),
     ('it->second.generation','it->second->generation'),('it->second.restore(ctx)','it->second->restore(ctx)'))
edit(rel/'launch.py',("'--cache-ram','0'","'--cache-ram','96'"))
