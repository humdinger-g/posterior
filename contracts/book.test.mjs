import {test} from 'node:test'
import assert from 'node:assert/strict'
import { ZeroHash } from 'ethers'
import { makeChain } from './local.mjs'
test('firm two-sided inventory, partial fills, complement allocation and release',async t=>{
  const {rpc,provider,maker,trader,book,ledger}=await makeChain()
  t.after(()=>rpc.disconnect())
  const parent=257n,target='0x02'+'00'.repeat(30)
  const send=async tx=>(await tx).wait()
  for(const person of [maker,trader]){
    await send(ledger.mint(person,parent,100000n))
    await send(ledger.connect(person).setApprovalForAll(book,true))
  }
  const end=(await provider.getBlock('latest')).timestamp+600
  const post=()=>book.post(ZeroHash,target,parent,4900,5100,10,end)
  await send(post())
  assert.equal(await ledger.balance(book,parent),98000n)
  await assert.rejects(post())
  await assert.rejects(book.release(1))
  const take=(yes,lots,max)=>book.connect(trader).take(1,yes,lots,max)
  await assert.rejects(take(true,4,20399))
  await send(take(true,4,20400))
  await send(take(false,2,10200))
  await assert.rejects(take(true,7,50000))
  const y=await book.child(parent,target,true), n=await book.child(parent,target,false)
  assert.equal(await ledger.balance(trader,y),40000n)
  assert.equal(await ledger.balance(trader,n),20000n)
  assert.equal(await ledger.balance(maker,y),20000n)
  assert.equal(await ledger.balance(maker,n),40000n)
  await rpc.request({method:'evm_increaseTime',params:[601]})
  await rpc.request({method:'evm_mine',params:[]})
  await assert.rejects(take(false,1,5100))
  await send(book.release(1))
  assert.equal(await ledger.balance(book,parent),0n)
  assert.equal(await ledger.balance(maker,parent),70600n)
  assert.equal(await ledger.balance(trader,parent),69400n)
  await assert.rejects(book.release(1))
})
