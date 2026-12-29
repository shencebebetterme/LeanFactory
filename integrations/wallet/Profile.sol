// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.35;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {Multicall} from "@openzeppelin/contracts/utils/Multicall.sol";

// Runtime bytecode for fresh local test processes. No constructor state is assumed.
address constant ESCROW = 0x1111111111111111111111111111111111111111;
address constant PAY = 0x2222222222222222222222222222222222222222;
address constant GATEWAY = 0x3333333333333333333333333333333333333333;
address constant OUT = 0x4444444444444444444444444444444444444444;

contract FixtureToken is ERC20 {
    constructor() ERC20("Fixture", "FIX") {}
    function seed(address owner, uint256 amount) external {
        require(totalSupply() == 0);
        _mint(owner, amount);
    }
}

contract Gateway is Multicall {
    event Marked(uint256 indexed id);
    event Delivered(uint256 indexed id, address recipient, uint256 requested);

    function mark(uint256 id) external {
        emit Marked(id);
    }

    function unitsToMove(uint256 units) internal pure virtual returns (uint256) {
        return units;
    }

    function deliver(uint256 id, address beneficiary, uint256 units, address recipient) external {
        require(id == 42 && block.timestamp >= 1700000000 && block.timestamp <= 1700000060);
        require(ERC20(OUT).transferFrom(msg.sender, beneficiary, unitsToMove(units)));
        emit Delivered(id, recipient, units);
    }
}

// Same outer calldata and gateway events, but the token moves one unit less.
contract ShortGateway is Gateway {
    function unitsToMove(uint256 units) internal pure override returns (uint256) {
        return units - 1;
    }
}

// Deliberately trusted test relay. This contract does not verify a remote chain.
contract FixtureEscrow {
    function settle(address recipient, address maker) external {
        require(ERC20(PAY).transfer(recipient, 101));
        require(ERC20(PAY).transfer(maker, 9));
    }
}

struct Assumption { string name; bytes data; }
struct ResolvedOrder { bytes[] steps; bytes[] variables; bytes[] payments; Assumption[] assumptions; }
struct Payload {
    uint256 id;
    address maker;
    address beneficiary;
    uint256 units;
    uint256 minimum;
    uint256 cap;
    uint256 fromTime;
    uint256 untilTime;
}

// One concrete ERC-7683 profile mirroring the independent Lean and viem encoders.
contract FixtureResolver {
    function ia(uint8 chain, address who) private pure returns (bytes memory) {
        return abi.encodePacked(hex"0001000001", chain, hex"14", who);
    }

    function literal(uint256 n) private pure returns (bytes memory) {
        return abi.encodeWithSignature("Constant(uint256)", n);
    }

    function resolve(bytes calldata payload) external pure returns (ResolvedOrder memory result) {
        Payload memory p = abi.decode(payload, (Payload));
        bytes[] memory args = new bytes[](4);
        args[0] = abi.encode("", p.id);
        args[1] = abi.encode("", p.beneficiary);
        args[2] = abi.encode("", p.units);
        args[3] = abi.encode(uint256(0));
        bytes[] memory attrs = new bytes[](3);
        attrs[0] = abi.encodeWithSignature("SpendsERC20(bytes,bytes,bytes,bytes)",
            ia(10, OUT), literal(p.units), ia(10, GATEWAY), ia(10, p.beneficiary));
        attrs[1] = abi.encodeWithSignature("TimingBounds(string,bytes,bytes)",
            "block.timestamp", literal(p.fromTime), literal(p.untilTime));
        attrs[2] = abi.encodeWithSignature("RevertPolicy(string,bytes)", "abort",
            abi.encodeWithSignature("Unavailable()"));
        result.steps = new bytes[](1);
        result.steps[0] = abi.encodeWithSignature("Call(bytes,bytes4,bytes[],bytes[])",
            ia(10, GATEWAY), Gateway.deliver.selector, args, attrs);
        result.variables = new bytes[](1);
        result.variables[0] = abi.encodeWithSignature("PaymentRecipient()");
        result.payments = new bytes[](1);
        result.payments[0] = abi.encodeWithSignature("ERC20(bytes,bytes,bytes,uint256,uint256,uint256)",
            ia(1, PAY), ia(1, ESCROW), literal(p.minimum), uint256(0), uint256(0), uint256(60));
        result.assumptions = new Assumption[](2);
        result.assumptions[0] = Assumption("FrozenEscrowV1", payload);
        result.assumptions[1] = Assumption("DestinationFinalityV1",
            abi.encode(uint256(10), GATEWAY, OUT, p.id));
    }
}
