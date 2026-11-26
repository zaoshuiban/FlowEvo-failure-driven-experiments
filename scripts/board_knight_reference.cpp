// Independent host scoring reference, not a learned program and never sent to Teacher.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
int main() {
    constexpr int W=8, K=31, S=256, T=K+1;
    std::vector<std::uint64_t> dp(S*S*T,0), next(dp.size());
    int pop[S]; for(int m=0;m<S;++m) pop[m]=__builtin_popcount((unsigned)m);
    dp[0]=1;
    for(int row=0;row<8;++row) {
        std::fill(next.begin(),next.end(),0);
        for(int a=0;a<S;++a) for(int b=0;b<S;++b) {
            int free=(S-1)&~((b<<2)|(b>>2)|(a<<1)|(a>>1));
            for(int k=0;k<=K;++k) {
                auto n=dp[(a*S+b)*T+k]; if(!n) continue;
                for(int m=free;;m=(m-1)&free) {
                    int kk=k+pop[m];
                    if(kk<=K && kk+(7-row)*W>=K) next[(b*S+m)*T+kk]+=n;
                    if(!m) break;
                }
            }
        }
        dp.swap(next);
    }
    std::uint64_t total=0;
    for(int a=0;a<S;++a)for(int b=0;b<S;++b)total+=dp[(a*S+b)*T+K];
    std::cout<<total<<'\n';
}
