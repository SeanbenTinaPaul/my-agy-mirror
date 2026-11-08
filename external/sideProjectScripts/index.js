//create binary search tree from sorted array
function sortedArrayToBST(arr) {
    if (!arr.length) return null;  
    const mid = Math.floor(arr.length / 2);
    const node = {
        value: arr[mid],
        left: sortedArrayToBST(arr.slice(0, mid)),
        right: sortedArrayToBST(arr.slice(mid + 1))
    };
    return node;
}
//example usage
const sortedArr = [1, 2, 3, 4, 5, 6, 7];
const bstRoot = sortedArrayToBST(sortedArr);
console.log(JSON.stringify(bstRoot, null, 2));

//function to perform inorder traversal of BST
function inorderTraversal(node) {
    if (node) {
        inorderTraversal(node.left);
        console.log(node.value);
        inorderTraversal(node.right);
    }
}   
//example usage of inorder traversal
console.log("Inorder Traversal of BST:");
inorderTraversal(bstRoot);


//function to search for a value in BST
function searchBST(node, target) {
    if (!node) return false;
    if (node.value === target) return true;
    if (target < node.value) return searchBST(node.left, target);
    return searchBST(node.right, target);
}
//example usage of search function
const targetValue = 5;
const isFound = searchBST(bstRoot, targetValue);
console.log(`Value ${targetValue} found in BST: ${isFound}`);

//function to perform postorder traversal of BST
function postorderTraversal(node) {
    if (node) {
        postorderTraversal(node.left);
        postorderTraversal(node.right);
        console.log(node.value);
    }
}   
//example usage of postorder traversal
console.log("Postorder Traversal of BST:");
postorderTraversal(bstRoot);

//function to perform preorder traversal of BST
function preorderTraversal(node) {
    if (node) {
        console.log(node.value);
        preorderTraversal(node.left);
        preorderTraversal(node.right);
    }
}   
//example usage of preorder traversal
console.log("Preorder Traversal of BST:");
preorderTraversal(bstRoot);

//function to perform levelorder traversal of BST
function levelorderTraversal(node) {
    const queue = [node];
    while (queue.length > 0) {
        const current = queue.shift();
        console.log(current.value);
        if (current.left) queue.push(current.left);
        if (current.right) queue.push(current.right);
    }
}   
//example usage of levelorder traversal
console.log("Levelorder Traversal of BST:");
levelorderTraversal(bstRoot);

//function to perform levelorder traversal of BST
function levelorderTraversal(node) {
    const queue = [node];
    while (queue.length > 0) {
        const current = queue.shift();
        console.log(current.value);
        if (current.left) queue.push(current.left);
        if (current.right) queue.push(current.right);
    }
}   
//example usage of levelorder traversal
console.log("Levelorder Traversal of BST:");
levelorderTraversal(bstRoot);