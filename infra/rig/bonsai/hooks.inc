namespace {
Bank bank;
Partial target_cache;
struct Ticket { uint64_t signature; int id; int size; };
constexpr uint64_t signature=0x42414e4b30315431ULL;
int serial=0;
bool is_target(llama_context *ctx,llama_seq_id seq,llama_state_seq_flags flags) {
    return ctx && seq==0 && flags==LLAMA_STATE_SEQ_FLAGS_NONE &&
        ctx->get_cparams().ctx_type==LLAMA_CONTEXT_TYPE_DEFAULT;
}
size_t archive_prompt(llama_context *ctx,uint8_t *dst) {
    Ticket ticket{signature,0,0};
    int pos=int(peer_history.size());
    if(pos>=512 && pos<=27000 && serial<INT32_MAX) {
        auto start=prefix::Clock::now();
        int id=++serial;
        if (bank.save(id,ctx,pos,target_cache) && peer_checkpoint(save_bank,id)) {
            bank.entries.at(id).history=peer_history;
            ticket.id=id;
            ticket.size=pos;
            fprintf(stderr,"archived prompt id=%d rows=%d ms=%.2f\n",id,pos,prefix::elapsed(start));
        } else bank.entries.erase(id);
    }
    memcpy(dst,&ticket,sizeof(ticket));
    return sizeof(ticket);
}
size_t resume_prompt(llama_context *ctx, const Ticket &ticket) {
    auto start=prefix::Clock::now();
    auto it=bank.entries.find(ticket.id);
    if(it==bank.entries.end() || it->second.position!=ticket.size) return 0;
    int pos=0;
    if(!bank.load(ticket.id,ctx,pos,target_cache) || !peer_checkpoint(restore_bank,ticket.id)){
        target_cache.clear(); peer_history.clear();
        return 0;
    }
    peer_history=std::move(it->second.history);
    bank.entries.erase(it);
    fprintf(stderr,"restored prompt id=%d rows=%d ms=%.2f\n",ticket.id,pos,prefix::elapsed(start));
    return sizeof(ticket);
}
}
