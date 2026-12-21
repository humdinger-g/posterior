// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IPositions {
    function safeTransferFrom(address from,address to,uint256 id,uint256 qty,bytes calldata data) external;
    function setApprovalForAll(address operator,bool allowed) external;
}
interface IRouter {
    function wrap(uint256 id,uint256 qty) external;
    function splitOnCondition(uint256 parent,bytes31 condition,uint256 qty) external;
}
interface ICombinations {
    function getConditionId(uint256[] memory legs) external view returns(bytes31);
}

/// Experimental, unaudited. Each quote funds one branch. The validator groups
/// all branch quotes into a service job. Positions are in base units.
contract BranchBook {
    uint256 constant SCALE = 10000;
    IPositions public immutable positions;
    IRouter public immutable router;
    ICombinations public immutable combinations;
    struct Quote {
        address maker;
        bytes31 target;
        uint256 parent;
        uint256 bid;
        uint256 ask;
        uint256 yesLeft;
        uint256 noLeft;
        uint256 expiry;
    }
    mapping(uint256 => Quote) public quotes;
    uint256 public count;
    bool private active;
    event Posted(uint256 indexed id, address indexed maker, bytes32 indexed round,
                 bytes31 target,uint256 parent,uint256 bid,uint256 ask,uint256 lots,uint256 expiry);
    event Filled(uint256 indexed id,address indexed trader,bool yes,uint256 lots,uint256 cost);
    event Released(uint256 indexed id,uint256 quantity);

    constructor(IPositions ledger,IRouter r,ICombinations module) {
        positions=ledger;
        router=r;
        combinations=module;
        ledger.setApprovalForAll(address(r),true);
    }
    modifier locked() {
        require(!active,"reentry");
        active=true;
        _;
        active=false;
    }

    function onERC1155Received(address operator,address,uint256,uint256,bytes calldata)
        external view returns(bytes4)
    {
        require(msg.sender==address(positions) && operator==address(this) && active,"unexpected");
        return this.onERC1155Received.selector;
    }

    function post(bytes32 round,bytes31 target,uint256 parent,uint256 bid,uint256 ask,
                  uint256 lots,uint256 expiry) external locked returns(uint256 id) {
        require(bid>0 && bid<=ask && ask<SCALE && lots>0 && expiry>block.timestamp,"terms");
        require(uint8(parent)<2 && bytes31(bytes32(parent))!=target,"pair");
        id=++count;
        quotes[id]=Quote(msg.sender,target,parent,bid,ask,lots,lots,expiry);
        // Selling YES at ask means buying its complement at 1-ask.
        positions.safeTransferFrom(msg.sender,address(this),parent,lots*(bid+SCALE-ask),"");
        emit Posted(id,msg.sender,round,target,parent,bid,ask,lots,expiry);
    }

    function child(uint256 parent,bytes31 target,bool yes) public view returns(uint256) {
        uint256 t=uint256(bytes32(target)) | (yes ? 0 : 1);
        uint256[] memory legs=new uint256[](2);
        (legs[0],legs[1])=parent<t ? (parent,t) : (t,parent);
        return uint256(bytes32(combinations.getConditionId(legs)));
    }

    function take(uint256 id,bool yes,uint256 lots,uint256 maxCost) external locked {
        Quote storage q=quotes[id];
        require(block.timestamp<q.expiry && lots>0 && q.maker!=msg.sender,"unavailable");
        uint256 cost=lots*(yes ? q.ask : SCALE-q.bid);
        require(cost<=maxCost,"limit");
        if(yes) q.yesLeft-=lots;
        else q.noLeft-=lots;
        uint256 amount=lots*SCALE;
        positions.safeTransferFrom(msg.sender,address(this),q.parent,cost,"");
        uint256[] memory parentLegs=new uint256[](1);
        parentLegs[0]=q.parent;
        uint256 wrapped=uint256(bytes32(combinations.getConditionId(parentLegs)));
        router.wrap(q.parent,amount);
        router.splitOnCondition(wrapped,q.target,amount);
        positions.safeTransferFrom(address(this),msg.sender,child(q.parent,q.target,yes),amount,"");
        positions.safeTransferFrom(address(this),q.maker,child(q.parent,q.target,!yes),amount,"");
        emit Filled(id,msg.sender,yes,lots,cost);
    }

    function release(uint256 id) external locked {
        Quote storage q=quotes[id];
        require(block.timestamp>=q.expiry,"firm");
        uint256 unused=q.yesLeft*(SCALE-q.ask)+q.noLeft*q.bid;
        require(unused>0,"empty");
        q.yesLeft=0;
        q.noLeft=0;
        positions.safeTransferFrom(address(this),q.maker,q.parent,unused,"");
        emit Released(id,unused);
    }
}
