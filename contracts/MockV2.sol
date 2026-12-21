// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
import "./BranchBook.sol";

/// Local-only stand-in for the three Polygon contracts. Never use as an oracle.
contract MockV2 is IPositions, IRouter, ICombinations {
    mapping(address=>mapping(uint256=>uint256)) public balance;
    mapping(address=>mapping(address=>bool)) public approved;
    mapping(uint256=>uint256) private original;
    mapping(uint256=>uint256) private root;
    mapping(uint256=>uint256) private leg;
    mapping(uint256=>uint256) public result;
    mapping(address=>uint256) public cash;
    function resolve(uint256 condition,bool yes) external {
        require(condition>0 && condition%256==0 && result[condition]==0);
        result[condition]=yes?1:2;
    }
    function pays(uint256 position) public view returns(bool){
        uint256 answer=result[position & ~uint256(255)];
        require(answer!=0);
        return (position%256)+1==answer;
    }
    function redeem(uint256 id) external {
        uint256 n=balance[msg.sender][id];
        require(n>0 && root[id]!=0);
        balance[msg.sender][id]=0;
        if(pays(root[id]) && pays(leg[id])) cash[msg.sender]+=n;
    }
    function mint(address account,uint256 id,uint256 n) external {balance[account][id]+=n;}
    function setApprovalForAll(address agent,bool yes) external {approved[msg.sender][agent]=yes;}
    function safeTransferFrom(address from,address to,uint256 id,uint256 n,bytes calldata data) external {
        require(from==msg.sender || approved[from][msg.sender]);
        balance[from][id]-=n;
        balance[to][id]+=n;
        if(to.code.length>0){
            require(BranchBook(to).onERC1155Received(msg.sender,from,id,n,data)==0xf23a6e61);
        }
    }
    function getConditionId(uint256[] memory legs) public pure returns(bytes31) {
        return bytes31(keccak256(abi.encode(legs)));
    }
    function wrap(uint256 id,uint256 n) external {
        require(approved[msg.sender][address(this)]);
        uint256[] memory legs=new uint256[](1);
        legs[0]=id;
        uint256 wrapped=uint256(bytes32(getConditionId(legs)));
        original[wrapped]=id;
        balance[msg.sender][id]-=n;
        balance[msg.sender][wrapped]+=n;
    }
    function splitOnCondition(uint256 wrapped,bytes31 target,uint256 n) external {
        uint256 parent=original[wrapped];
        balance[msg.sender][wrapped]-=n;
        for(uint256 i=0;i<2;i++){
            uint256 t=uint256(bytes32(target))+i;
            uint256[] memory legs=new uint256[](2);
            legs[0]=t<parent?t:parent;
            legs[1]=t<parent?parent:t;
            uint256 id=uint256(bytes32(getConditionId(legs)));
            root[id]=parent;
            leg[id]=t;
            balance[msg.sender][id]+=n;
        }
    }
}
