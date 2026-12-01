// Printable one-Mac desktop cradle. Units: mm. Front is y=0.
// Lower a second empty cradle onto the tabs from above.
slot=37.5;
play=0.35;  // socket clearance on each face
width=80;
base=5;
$fn=32;
module rounded(x,y,w,d,h,r=2) {
    translate([x+r,y+r,0]) linear_extrude(h) hull()
        for(i=[0,w-2*r],j=[0,d-2*r]) translate([i,j]) circle(r=r);
}
// Male and female use the same planar profile at each joint.
module key2d(){
    polygon([[-1,-3],[1,-3],[6,-6],[8,-6],[8,6],[6,6],[1,3],[-1,3]]);
}
module cheek(right,y) {
    // Flat vertical bearing face with flared foot and eased top entry.
    x=(width-slot)/2;
    module left(){
        hull(){
            rounded(x-11,y-8,11,16,base,2);
            translate([0,0,36]) rounded(x-4.8,y-5,4.8,10,1,1.3);
        }
        hull(){
            translate([0,0,36]) rounded(x-4.8,y-5,4.8,10,1,1.3);
            translate([0,0,40]) rounded(x-4.8,y-4,3.3,8,1,1);
        }
    }
    if(right) translate([width,0,0]) mirror([1,0,0]) left(); else left();
}
difference(){
    union(){
        // Feet are full width only at the two support stations.
        for(y=[32,146]){
            rounded(0,y-10,width,20,base,2.5);
            for(s=[0,1]) cheek(s,y);
            translate([width,y,0]) linear_extrude(base) key2d();
        }
        for(x=[15,width-20]) rounded(x,22,5,134,4,1.5);
        // Center stop transfers insertion force back into the front beam.
        rounded(width/2-6,0,12,34,base,2);
        hull(){
            rounded(width/2-6,0,12,12,base,2);
            translate([0,0,17]) rounded(width/2-5,0,10,5,1,1.5);
        }
    }
    for(y=[32,146]) translate([0,y,-1]) linear_extrude(base+2)
        offset(delta=play) key2d();
}
